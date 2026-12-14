package io.caudal.server.service;

import io.caudal.core.BucketClock;
import io.caudal.core.EdgeKey;
import io.caudal.core.Event;
import io.caudal.core.FocusItem;
import io.caudal.core.MemoryEngine;
import io.caudal.core.SpaceConfig;
import io.caudal.server.CaudalProperties.DecayClock;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class SpaceManagerTest {

    private final BucketClock clock = new BucketClock(30);

    private SpaceManager manager(DecayClock decayClock) {
        return new SpaceManager(new MemoryEngine(), clock, SpaceConfig.DEFAULT, decayClock);
    }

    private static Event event(String dst, double intensity, Instant timestamp) {
        return new Event("user", dst, intensity, "chat", timestamp, Map.of());
    }

    @Test
    void arrivalClock_ignoresEventTimestamps() {
        SpaceManager manager = manager(DecayClock.ARRIVAL);
        Instant twoHoursAgo = Instant.now().minus(Duration.ofHours(2));

        long now = manager.applyEvents("s", List.of(event("topic:old", 1.0, twoHoursAgo)));

        long lastUpdated = manager.getSpaceState("s")
                .getEdge(new EdgeKey("user", "topic:old")).lastUpdatedBucket();
        assertThat(lastUpdated).isEqualTo(now);
    }

    @Test
    void eventClock_decaysFromEventTimestamp() {
        SpaceManager manager = manager(DecayClock.EVENT);
        Instant twoHoursAgo = Instant.now().minus(Duration.ofHours(2));

        manager.applyEvents("s", List.of(
                event("topic:old", 5.0, twoHoursAgo),
                event("topic:new", 1.0, Instant.now())
        ));

        List<FocusItem> focus = manager.focus("s", 3);
        assertThat(focus.get(1).id()).isEqualTo("topic:new");
        assertThat(focus.get(2).id()).isEqualTo("topic:old");
    }

    @Test
    void eventClock_clampsFutureTimestampsToArrival() {
        SpaceManager manager = manager(DecayClock.EVENT);
        Instant nextWeek = Instant.now().plus(Duration.ofDays(7));

        long now = manager.applyEvents("s", List.of(event("topic:x", 1.0, nextWeek)));

        long lastUpdated = manager.getSpaceState("s")
                .getEdge(new EdgeKey("user", "topic:x")).lastUpdatedBucket();
        assertThat(lastUpdated).isEqualTo(now);
    }

    @Test
    void eventClock_usesArrivalWhenTimestampMissing() {
        SpaceManager manager = manager(DecayClock.EVENT);

        long now = manager.applyEvents("s", List.of(event("topic:x", 1.0, null)));

        long lastUpdated = manager.getSpaceState("s")
                .getEdge(new EdgeKey("user", "topic:x")).lastUpdatedBucket();
        assertThat(lastUpdated).isEqualTo(now);
    }

    private static double score(SpaceManager manager, String space, String dst) {
        return manager.next(space, "user", 5).stream()
                .filter(i -> i.id().equals(dst)).findFirst().orElseThrow().score();
    }

    @Test
    void halfLife_perSpace_decaysThatSpaceOnly() {
        SpaceManager manager = manager(DecayClock.EVENT);
        Instant fourMinutesAgo = Instant.now().minus(Duration.ofMinutes(4));
        manager.setHalfLife("chat", 120.0);

        manager.applyEvents("chat", List.of(event("topic:a", 1.0, fourMinutesAgo)));
        manager.applyEvents("work", List.of(event("topic:a", 1.0, fourMinutesAgo)));

        // Four minutes at a 2-minute half-life leave about a quarter; the default keeps about 80%.
        assertThat(score(manager, "chat", "topic:a")).isBetween(0.2, 0.3);
        assertThat(score(manager, "work", "topic:a")).isBetween(0.75, 0.85);
    }

    @Test
    void halfLife_changeAppliesToAnExistingSpace_andNullGoesBackToDefault() {
        SpaceManager manager = manager(DecayClock.EVENT);
        manager.applyEvents("s", List.of(event("topic:a", 1.0, Instant.now().minus(Duration.ofMinutes(4)))));
        double before = score(manager, "s", "topic:a");

        manager.setHalfLife("s", 120.0);
        assertThat(score(manager, "s", "topic:a")).isLessThan(before);
        assertThat(manager.halfLifeOverride("s")).isEqualTo(120.0);

        manager.setHalfLife("s", null);
        assertThat(score(manager, "s", "topic:a")).isEqualTo(before);
        assertThat(manager.configFor("s")).isEqualTo(SpaceConfig.DEFAULT);
    }

    @Test
    void deleteSpace_forgetsItsHalfLife() {
        SpaceManager manager = manager(DecayClock.ARRIVAL);
        manager.setHalfLife("s", 120.0);
        manager.applyEvents("s", List.of(event("topic:a", 1.0, null)));

        manager.deleteSpace("s");

        assertThat(manager.halfLifeOverride("s")).isNull();
    }
}
