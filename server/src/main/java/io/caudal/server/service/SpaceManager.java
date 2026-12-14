package io.caudal.server.service;

import io.caudal.core.BucketClock;
import io.caudal.core.Event;
import io.caudal.core.FocusItem;
import io.caudal.core.MemoryEngine;
import io.caudal.core.Modulation;
import io.caudal.core.NextHopItem;
import io.caudal.core.PathwayResult;
import io.caudal.core.SpaceConfig;
import io.caudal.core.SpaceSnapshot;
import io.caudal.core.SpaceState;
import io.caudal.server.CaudalProperties;
import io.caudal.server.CaudalProperties.DecayClock;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;

@Service
public class SpaceManager {

    private final MemoryEngine engine;
    private final BucketClock clock;
    private final SpaceConfig defaultConfig;
    private final DecayClock decayClock;
    private final Map<String, SpaceState> spaces = new ConcurrentHashMap<>();
    private final Map<String, Double> halfLives = new ConcurrentHashMap<>();
    private final Map<String, ReadWriteLock> locks = new ConcurrentHashMap<>();

    @Autowired
    public SpaceManager(MemoryEngine engine, BucketClock clock, SpaceConfig defaultConfig,
                        CaudalProperties props) {
        this(engine, clock, defaultConfig, props.decayClock());
    }

    public SpaceManager(MemoryEngine engine, BucketClock clock, SpaceConfig defaultConfig,
                        DecayClock decayClock) {
        this.engine = engine;
        this.decayClock = decayClock;
        this.clock = clock;
        this.defaultConfig = defaultConfig;
    }

    public long applyEvents(String spaceId, List<Event> events) {
        return applyEventsAndModulations(spaceId, events, null);
    }

    public long applyEventsAndModulations(String spaceId, List<Event> events, List<Modulation> modulations) {
        long bucket = clock.nowBucket();
        applyEventsReceivedAt(spaceId, events, modulations, bucket);
        return bucket;
    }

    /**
     * Applies events the server received in {@code receivedBucket}. Live ingest passes the
     * current bucket; recovery passes the bucket each logged event arrived in.
     */
    public void applyEventsReceivedAt(String spaceId, List<Event> events, List<Modulation> modulations,
                                      long receivedBucket) {
        ReadWriteLock lock = lockFor(spaceId);
        lock.writeLock().lock();
        try {
            SpaceState space = spaces.computeIfAbsent(spaceId, id -> new SpaceState(id, configFor(id)));
            engine.applyEvents(space, events, event -> decayBucket(event, receivedBucket));
            if (modulations != null && !modulations.isEmpty()) {
                engine.applyModulations(space, modulations);
            }
        } finally {
            lock.writeLock().unlock();
        }
    }

    private long decayBucket(Event event, long receivedBucket) {
        if (decayClock == DecayClock.EVENT && event.timestamp() != null) {
            return Math.min(clock.toBucket(event.timestamp()), receivedBucket);
        }
        return receivedBucket;
    }

    public void applyModulations(String spaceId, List<Modulation> modulations) {
        ReadWriteLock lock = lockFor(spaceId);
        lock.writeLock().lock();
        try {
            SpaceState space = spaces.computeIfAbsent(spaceId, id -> new SpaceState(id, configFor(id)));
            engine.applyModulations(space, modulations);
        } finally {
            lock.writeLock().unlock();
        }
    }

    public List<FocusItem> focus(String spaceId, int k) {
        long bucket = clock.nowBucket();
        ReadWriteLock lock = lockFor(spaceId);
        lock.readLock().lock();
        try {
            SpaceState space = spaces.get(spaceId);
            if (space == null) {
                return List.of();
            }
            return engine.focus(space, k, bucket);
        } finally {
            lock.readLock().unlock();
        }
    }

    public List<NextHopItem> next(String spaceId, String src, int k) {
        long bucket = clock.nowBucket();
        ReadWriteLock lock = lockFor(spaceId);
        lock.readLock().lock();
        try {
            SpaceState space = spaces.get(spaceId);
            if (space == null) {
                return List.of();
            }
            return engine.next(space, src, k, bucket);
        } finally {
            lock.readLock().unlock();
        }
    }

    public PathwayResult pathways(String spaceId, String start, int ants, int maxSteps,
        int k, Long seed) {
        long bucket = clock.nowBucket();
        ReadWriteLock lock = lockFor(spaceId);
        lock.readLock().lock();
        try {
            SpaceState space = spaces.get(spaceId);
            if (space == null) {
                return new PathwayResult(List.of(), List.of());
            }
            return engine.pathways(space, start, ants, maxSteps, k, seed, bucket);
        } finally {
            lock.readLock().unlock();
        }
    }

    public SpaceSnapshot snapshot(String spaceId) {
        long bucket = clock.nowBucket();
        ReadWriteLock lock = lockFor(spaceId);
        lock.readLock().lock();
        try {
            SpaceState space = spaces.get(spaceId);
            if (space == null) {
                return null;
            }
            return engine.snapshot(space, bucket);
        } finally {
            lock.readLock().unlock();
        }
    }

    public void restoreSpace(SpaceSnapshot snap) {
        ReadWriteLock lock = lockFor(snap.spaceId());
        lock.writeLock().lock();
        try {
            spaces.put(snap.spaceId(), engine.restore(snap, configFor(snap.spaceId())));
        } finally {
            lock.writeLock().unlock();
        }
    }

    public boolean deleteSpace(String spaceId) {
        ReadWriteLock lock = lockFor(spaceId);
        lock.writeLock().lock();
        try {
            halfLives.remove(spaceId);
            return spaces.remove(spaceId) != null;
        } finally {
            lock.writeLock().unlock();
            locks.remove(spaceId);
        }
    }

    /**
     * Sets how fast a space forgets: its scores halve every {@code halfLifeSeconds}.
     * {@code null} goes back to the server default. Applies to the space now, and to the
     * space if it is created later.
     */
    public void setHalfLife(String spaceId, Double halfLifeSeconds) {
        ReadWriteLock lock = lockFor(spaceId);
        lock.writeLock().lock();
        try {
            if (halfLifeSeconds == null) {
                halfLives.remove(spaceId);
            } else {
                SpaceConfig.decayPerBucketForHalfLife(halfLifeSeconds, clock.bucketSizeSeconds());
                halfLives.put(spaceId, halfLifeSeconds);
            }
            SpaceState space = spaces.get(spaceId);
            if (space != null) {
                space.setConfig(configFor(spaceId));
            }
        } finally {
            lock.writeLock().unlock();
        }
    }

    /** The space's own half-life in seconds, or null when it uses the server default. */
    public Double halfLifeOverride(String spaceId) {
        return halfLives.get(spaceId);
    }

    /** The config a space uses: the server default, with the space's half-life if it has one. */
    public SpaceConfig configFor(String spaceId) {
        Double halfLife = halfLives.get(spaceId);
        if (halfLife == null) {
            return defaultConfig;
        }
        return defaultConfig.withDecayPerBucket(
                SpaceConfig.decayPerBucketForHalfLife(halfLife, clock.bucketSizeSeconds()));
    }

    public List<String> spaceIds() {
        return List.copyOf(spaces.keySet());
    }

    public SpaceState getSpaceState(String spaceId) {
        ReadWriteLock lock = lockFor(spaceId);
        lock.readLock().lock();
        try {
            return spaces.get(spaceId);
        } finally {
            lock.readLock().unlock();
        }
    }

    public BucketClock clock() {
        return clock;
    }

    private ReadWriteLock lockFor(String spaceId) {
        return locks.computeIfAbsent(spaceId, id -> new ReentrantReadWriteLock());
    }
}
