package io.caudal.server.controller;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.hamcrest.Matchers.closeTo;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.caudal.server.CaudalApplication;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(
    classes = CaudalApplication.class,
    properties = {
        "caudal.auth.disabled=true",
        "spring.datasource.url=jdbc:h2:mem:spacetest;MODE=PostgreSQL;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver"
    }
)
@AutoConfigureMockMvc
class SpaceControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @Test
    void deleteSpace_existingSpace_returns200() throws Exception {
        mockMvc.perform(post("/api/v1/events")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "space": "user:alice",
                      "events": [{"src": "user:alice", "dst": "topic:java", "intensity": 1.0}]
                    }
                    """))
            .andExpect(status().isAccepted());

        mockMvc.perform(delete("/api/v1/spaces/user:alice"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.deleted").value("user:alice"))
            .andExpect(jsonPath("$.asOf").isNotEmpty());
    }

    @Test
    void deleteSpace_unknownSpace_returns404() throws Exception {
        mockMvc.perform(delete("/api/v1/spaces/user:unknown"))
            .andExpect(status().isNotFound())
            .andExpect(jsonPath("$.error").value("Space not found: user:unknown"));
    }

    @Test
    void deleteSpace_removesFromMemory() throws Exception {
        mockMvc.perform(post("/api/v1/events")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "space": "delete-test",
                      "events": [{"src": "user:alice", "dst": "topic:spring", "intensity": 3.0}]
                    }
                    """))
            .andExpect(status().isAccepted());

        // Confirm space has data before deletion
        mockMvc.perform(get("/api/v1/focus").param("space", "delete-test").param("k", "5"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.items[0].id").isString());

        mockMvc.perform(delete("/api/v1/spaces/delete-test"))
            .andExpect(status().isOk());

        // After deletion, focus returns empty (space is gone from memory)
        mockMvc.perform(get("/api/v1/focus").param("space", "delete-test").param("k", "5"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.items").isEmpty());
    }

    @Test
    void deleteSpace_twice_secondReturns404() throws Exception {
        mockMvc.perform(post("/api/v1/events")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "space": "delete-idempotent-test",
                      "events": [{"src": "user:bob", "dst": "topic:java", "intensity": 1.0}]
                    }
                    """))
            .andExpect(status().isAccepted());

        mockMvc.perform(delete("/api/v1/spaces/delete-idempotent-test"))
            .andExpect(status().isOk());

        mockMvc.perform(delete("/api/v1/spaces/delete-idempotent-test"))
            .andExpect(status().isNotFound());
    }

    @Test
    void settings_defaultComeFromTheServer() throws Exception {
        mockMvc.perform(get("/api/v1/spaces/settings-default/settings"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.space").value("settings-default"))
            .andExpect(jsonPath("$.source").value("server"))
            .andExpect(jsonPath("$.bucketSizeSeconds").value(30))
            .andExpect(jsonPath("$.decayPerBucket").value(0.0253))
            .andExpect(jsonPath("$.halfLifeSeconds", closeTo(810.0, 10.0)));
    }

    @Test
    void settings_putHalfLife_thenResetWithNull() throws Exception {
        mockMvc.perform(put("/api/v1/spaces/settings-chat/settings")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"halfLifeSeconds\": 120}"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.source").value("space"))
            .andExpect(jsonPath("$.halfLifeSeconds", closeTo(120.0, 1e-6)))
            .andExpect(jsonPath("$.decayPerBucket", closeTo(0.1591, 1e-4)));

        mockMvc.perform(get("/api/v1/spaces/settings-chat/settings"))
            .andExpect(jsonPath("$.source").value("space"));

        mockMvc.perform(put("/api/v1/spaces/settings-chat/settings")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"halfLifeSeconds\": null}"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.source").value("server"));
    }

    @Test
    void settings_rejectsOutOfRangeHalfLife() throws Exception {
        for (String bad : new String[]{"0", "-5", "0.5", "40000000"}) {
            mockMvc.perform(put("/api/v1/spaces/settings-bad/settings")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{\"halfLifeSeconds\": " + bad + "}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.error").isNotEmpty());
        }
    }

    @Test
    void deleteSpace_withOnlySettings_removesThem() throws Exception {
        mockMvc.perform(put("/api/v1/spaces/settings-only/settings")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"halfLifeSeconds\": 60}"))
            .andExpect(status().isOk());

        mockMvc.perform(delete("/api/v1/spaces/settings-only"))
            .andExpect(status().isOk());

        mockMvc.perform(get("/api/v1/spaces/settings-only/settings"))
            .andExpect(jsonPath("$.source").value("server"));
    }
}
