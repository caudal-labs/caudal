package io.caudal.server.service;

import io.caudal.core.BucketClock;
import io.caudal.core.Event;
import io.caudal.core.SpaceSnapshot;
import io.caudal.server.dto.EventRequest;
import io.caudal.server.persistence.PersistenceService;
import io.caudal.server.persistence.WalEntry;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

@Service
public class RecoveryService {

    private static final Logger log = LoggerFactory.getLogger(RecoveryService.class);

    private final PersistenceService persistence;
    private final SpaceManager spaceManager;
    private final JdbcTemplate jdbc;
    private final Timer replayTimer;

    public RecoveryService(PersistenceService persistence, SpaceManager spaceManager,
                           JdbcTemplate jdbc, MeterRegistry registry) {
        this.persistence = persistence;
        this.spaceManager = spaceManager;
        this.jdbc = jdbc;
        this.replayTimer = registry.timer("caudal.recovery.replay");
    }

    @EventListener(ApplicationReadyEvent.class)
    public void recover() {
        replayTimer.record(() -> {
            persistence.loadHalfLives().forEach(spaceManager::setHalfLife);

            List<String> spaceIds = jdbc.queryForList(
                    "SELECT DISTINCT space_id FROM snapshots UNION SELECT DISTINCT space_id FROM event_log",
                    String.class
            );

            for (String spaceId : spaceIds) {
                try {
                    recoverSpace(spaceId);
                } catch (Exception e) {
                    log.error("Failed to recover space={}", spaceId, e);
                }
            }

            log.info("Recovery complete: {} space(s) restored", spaceIds.size());
        });
    }

    /** Rebuilds one space from its latest snapshot plus the events logged after it. */
    public void recoverSpace(String spaceId) {
        SpaceSnapshot snap = persistence.loadLatestSnapshot(spaceId);
        Instant replayAfter;

        if (snap != null) {
            spaceManager.restoreSpace(snap);
            replayAfter = spaceManager.clock().toInstant(snap.bucket());
            log.info("Loaded snapshot for space={} bucket={}", spaceId, snap.bucket());
        } else {
            replayAfter = Instant.EPOCH;
        }

        List<WalEntry> walEntries = persistence.replayWalAfter(spaceId, replayAfter);
        if (walEntries.isEmpty()) {
            return;
        }

        // Replay each event in the bucket it arrived in, not at restart time, so events
        // logged before a restart keep the decay they had already accumulated.
        BucketClock clock = spaceManager.clock();
        List<Event> batch = new ArrayList<>();
        long batchBucket = clock.toBucket(walEntries.getFirst().arrivedAt());
        for (WalEntry entry : walEntries) {
            long bucket = clock.toBucket(entry.arrivedAt());
            if (bucket != batchBucket) {
                spaceManager.applyEventsReceivedAt(spaceId, batch, null, batchBucket);
                batch = new ArrayList<>();
                batchBucket = bucket;
            }
            batch.add(toCoreEvent(entry.event()));
        }
        spaceManager.applyEventsReceivedAt(spaceId, batch, null, batchBucket);
        log.info("Replayed {} WAL events for space={}", walEntries.size(), spaceId);
    }

    private static Event toCoreEvent(EventRequest.EventItem e) {
        return new Event(
                e.src(), e.dst(), e.intensity(), e.type(),
                e.timestamp() != null ? Instant.parse(e.timestamp()) : null,
                e.attrs() != null ? e.attrs() : Map.of()
        );
    }
}
