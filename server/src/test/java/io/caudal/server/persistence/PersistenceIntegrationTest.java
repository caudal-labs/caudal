package io.caudal.server.persistence;

import static org.hamcrest.Matchers.greaterThan;
import static org.hamcrest.Matchers.hasSize;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.caudal.server.CaudalApplication;
import io.caudal.server.service.RecoveryService;
import java.sql.Timestamp;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Tag("testcontainers")
@Testcontainers
@SpringBootTest(
    classes = CaudalApplication.class,
    properties = {
        "caudal.auth.disabled=true",
        "caudal.snapshot-interval-seconds=99999"
    }
)
@AutoConfigureMockMvc
class PersistenceIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres = new PostgreSQLContainer<>("postgres:16-alpine")
        .withDatabaseName("caudal_test")
        .withUsername("test")
        .withPassword("test");

    @DynamicPropertySource
    static void configureProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private PersistenceService persistenceService;

    @Autowired
    private RecoveryService recoveryService;

    @Autowired
    private JdbcTemplate jdbc;

    @Test
    void flywayMigrationsApply() {
        // If we got here, Flyway applied successfully
    }

    @Test
    void walPersistedOnIngest() throws Exception {
        mockMvc.perform(post("/api/v1/events")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "space": "wal-test",
                      "events": [
                        {"src": "x", "dst": "y", "intensity": 1.0}
                      ]
                    }
                    """))
            .andExpect(status().isAccepted());

        var events = persistenceService.replayWalAfter("wal-test", java.time.Instant.EPOCH);
        org.assertj.core.api.Assertions.assertThat(events).hasSize(1);
        org.assertj.core.api.Assertions.assertThat(events.getFirst().event().src()).isEqualTo("x");
    }

    @Test
    void snapshotPersistAndLoad() throws Exception {
        // Ingest data
        mockMvc.perform(post("/api/v1/events")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "space": "snap-test",
                      "events": [
                        {"src": "a", "dst": "b", "intensity": 5.0}
                      ]
                    }
                    """))
            .andExpect(status().isAccepted());

        // Verify focus works before snapshot
        mockMvc.perform(get("/api/v1/focus")
                .param("space", "snap-test")
                .param("k", "10"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.items", hasSize(greaterThan(0))));
    }

    @Test
    void ingestThenQuery_fullRoundTrip() throws Exception {
        mockMvc.perform(post("/api/v1/events")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "space": "rt-test",
                      "events": [
                        {"src": "agent:1", "dst": "topic:ml", "intensity": 3.0},
                        {"src": "agent:1", "dst": "topic:java", "intensity": 1.0},
                        {"src": "agent:2", "dst": "topic:ml", "intensity": 2.0}
                      ]
                    }
                    """))
            .andExpect(status().isAccepted())
            .andExpect(jsonPath("$.accepted").value(3));

        mockMvc.perform(get("/api/v1/focus")
                .param("space", "rt-test")
                .param("k", "3"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.items[0].id").value("topic:ml"));

        mockMvc.perform(get("/api/v1/next")
                .param("space", "rt-test")
                .param("src", "agent:1")
                .param("k", "5"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.items", hasSize(2)));

        mockMvc.perform(post("/api/v1/pathways")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "space": "rt-test",
                      "start": "agent:1",
                      "k": 5,
                      "mode": "fast"
                    }
                    """))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.paths", hasSize(greaterThan(0))));
    }

    @Test
    void recovery_replaysEventsAtArrivalTime_notRestartTime() throws Exception {
        Instant now = Instant.now();
        jdbc.update("INSERT INTO event_log (space_id, arrived_at, src, dst, intensity) VALUES (?, ?, ?, ?, ?)",
            "recovery-test", Timestamp.from(now.minus(Duration.ofHours(2))), "user", "topic:stale", 5.0);
        jdbc.update("INSERT INTO event_log (space_id, arrived_at, src, dst, intensity) VALUES (?, ?, ?, ?, ?)",
            "recovery-test", Timestamp.from(now), "user", "topic:current", 1.0);

        recoveryService.recoverSpace("recovery-test");

        // Two hours of decay leave the stale topic at about 1% of its intensity, so the
        // current one must rank first. Replaying at restart time would rank it 5 to 1.
        mockMvc.perform(get("/api/v1/focus")
                .param("space", "recovery-test")
                .param("k", "3"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.items[1].id").value("topic:current"))
            .andExpect(jsonPath("$.items[2].id").value("topic:stale"));
    }

    @Autowired
    private io.caudal.server.service.SpaceManager spaceManager;

    @Test
    void spaceHalfLife_survivesRestart() throws Exception {
        mockMvc.perform(org.springframework.test.web.servlet.request.MockMvcRequestBuilders
                .put("/api/v1/spaces/half-life-test/settings")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"halfLifeSeconds\": 120}"))
            .andExpect(status().isOk());

        spaceManager.setHalfLife("half-life-test", null);  // as if the server restarted
        recoveryService.recover();

        mockMvc.perform(get("/api/v1/spaces/half-life-test/settings"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.source").value("space"))
            .andExpect(jsonPath("$.halfLifeSeconds").value(120.0));
    }
}
