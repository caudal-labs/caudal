package io.caudal.core;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.within;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

/**
 * Runs the cases in conformance/engine-cases.json, which the Python engine in
 * mcp-server/src/caudal_mcp/embedded.py also runs. Both engines must give the same
 * answers; see AGENTS.md.
 */
class ConformanceTest {

    private static final Path CASES = Path.of("..", "conformance", "engine-cases.json");
    private static final double TOLERANCE = 1e-9;

    static Stream<Arguments> cases() throws IOException {
        JsonNode root = new ObjectMapper().readTree(Files.readString(CASES));
        List<Arguments> out = new ArrayList<>();
        root.get("cases").forEach(c -> out.add(Arguments.of(c.get("name").asText(), c)));
        return out.stream();
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("cases")
    void engineGivesTheSharedAnswers(String name, JsonNode testCase) {
        JsonNode cfg = testCase.get("config");
        SpaceConfig config = new SpaceConfig(
            10_000,
            cfg.path("maxEdges").asInt(100_000),
            cfg.path("minScoreToKeep").asDouble(1e-6),
            cfg.get("decayPerBucket").asDouble(),
            1.0,
            1.0);
        SpaceState space = new SpaceState("conformance", config);
        MemoryEngine engine = new MemoryEngine();

        for (JsonNode step : testCase.get("steps")) {
            if (step.has("apply")) {
                Map<Event, Long> buckets = new IdentityHashMap<>();
                List<Event> events = new ArrayList<>();
                for (JsonNode e : step.get("apply")) {
                    Event event = new Event(e.get("src").asText(), e.get("dst").asText(),
                        e.get("intensity").asDouble());
                    buckets.put(event, e.get("bucket").asLong());
                    events.add(event);
                }
                engine.applyEvents(space, events, buckets::get);
            } else if (step.has("modulate")) {
                List<Modulation> mods = new ArrayList<>();
                for (JsonNode m : step.get("modulate")) {
                    mods.add(new Modulation(m.get("entity").asText(), m.get("attention").asDouble(),
                        m.path("decay").asLong(0), 0));
                }
                engine.applyModulations(space, mods);
            } else if (step.has("next")) {
                JsonNode q = step.get("next");
                List<NextHopItem> got = engine.next(space, q.get("src").asText(), q.get("k").asInt(),
                    q.get("bucket").asLong());
                assertRanked(name, got.stream().map(i -> Map.entry(i.id(), i.score())).toList(), step.get("expect"));
            } else if (step.has("focus")) {
                JsonNode q = step.get("focus");
                List<FocusItem> got = engine.focus(space, q.get("k").asInt(), q.get("bucket").asLong());
                assertRanked(name, got.stream().map(i -> Map.entry(i.id(), i.score())).toList(), step.get("expect"));
            } else if (step.has("pathways")) {
                JsonNode q = step.get("pathways");
                PathwayResult got = engine.pathways(space, q.get("start").asText(), q.get("ants").asInt(),
                    q.get("maxSteps").asInt(), q.get("k").asInt(), 1L, q.get("bucket").asLong());
                JsonNode expect = step.get("expect");
                assertThat(got.paths()).as(name + ": paths").hasSize(expect.get("paths").size());
                for (int i = 0; i < got.paths().size(); i++) {
                    JsonNode p = expect.get("paths").get(i);
                    List<String> nodes = new ArrayList<>();
                    p.get("nodes").forEach(n -> nodes.add(n.asText()));
                    assertThat(got.paths().get(i).nodes()).as(name).isEqualTo(nodes);
                    assertThat(got.paths().get(i).score()).as(name).isCloseTo(p.get("score").asDouble(), within(TOLERANCE));
                }
                assertRanked(name, got.topEntities().stream().map(i -> Map.entry(i.id(), i.score())).toList(),
                    expect.get("topEntities"));
            } else if (step.has("edges")) {
                List<List<String>> got = space.edges().keySet().stream()
                    .map(k -> List.of(k.src(), k.dst()))
                    .sorted((a, b) -> (a.get(0) + "\u0000" + a.get(1)).compareTo(b.get(0) + "\u0000" + b.get(1)))
                    .toList();
                List<List<String>> expect = new ArrayList<>();
                step.get("expect").forEach(e -> expect.add(List.of(e.get(0).asText(), e.get(1).asText())));
                assertThat(got).as(name + ": edges").isEqualTo(expect);
            }
        }
    }

    private static void assertRanked(String name, List<Map.Entry<String, Double>> got, JsonNode expect) {
        assertThat(got).as(name + ": " + got).hasSize(expect.size());
        for (int i = 0; i < got.size(); i++) {
            assertThat(got.get(i).getKey()).as(name + ": item " + i).isEqualTo(expect.get(i).get("id").asText());
            assertThat(got.get(i).getValue()).as(name + ": score of " + got.get(i).getKey())
                .isCloseTo(expect.get(i).get("score").asDouble(), within(TOLERANCE));
        }
    }
}
