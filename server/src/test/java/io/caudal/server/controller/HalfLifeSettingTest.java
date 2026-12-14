package io.caudal.server.controller;

import static org.hamcrest.Matchers.closeTo;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.caudal.server.CaudalApplication;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

/** caudal.half-life (env CAUDAL_HALF_LIFE) sets the server default in plain time. */
@SpringBootTest(
    classes = CaudalApplication.class,
    properties = {
        "caudal.auth.disabled=true",
        "caudal.half-life=2m",
        "spring.datasource.url=jdbc:h2:mem:halflifetest;MODE=PostgreSQL;DB_CLOSE_DELAY=-1",
        "spring.datasource.driver-class-name=org.h2.Driver"
    }
)
@AutoConfigureMockMvc
class HalfLifeSettingTest {

    @Autowired
    private MockMvc mockMvc;

    @Test
    void serverHalfLife_becomesTheDefaultForEverySpace() throws Exception {
        mockMvc.perform(get("/api/v1/spaces/any/settings"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.source").value("server"))
            .andExpect(jsonPath("$.halfLifeSeconds", closeTo(120.0, 1e-6)))
            .andExpect(jsonPath("$.decayPerBucket", closeTo(0.1591, 1e-4)));
    }
}
