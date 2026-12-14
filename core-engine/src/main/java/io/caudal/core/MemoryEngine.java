package io.caudal.core;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.function.ToLongFunction;

public final class MemoryEngine {

    /** Applies every event as if it happened in {@code currentBucket}. */
    public void applyEvents(SpaceState space, List<Event> events, long currentBucket) {
        applyEvents(space, events, event -> currentBucket);
    }

    /**
     * Applies each event in the bucket {@code bucketOf} gives it. An event older than the
     * edge's last update is added already decayed, so the result does not depend on the
     * order events arrive in. Pruning runs as of the latest bucket in the batch.
     */
    public void applyEvents(SpaceState space, List<Event> events, ToLongFunction<Event> bucketOf) {
        if (events.isEmpty()) {
            return;
        }
        SpaceConfig config = space.config();
        long latestBucket = Long.MIN_VALUE;

        for (Event event : events) {
            long bucket = bucketOf.applyAsLong(event);
            latestBucket = Math.max(latestBucket, bucket);

            EdgeKey key = new EdgeKey(event.src(), event.dst());
            EdgeState edge = space.getOrCreateEdge(key, bucket);
            double deposit = event.intensity() * config.depositScale();

            if (bucket >= edge.lastUpdatedBucket()) {
                applyDecay(edge, bucket, config.decayPerBucket());
                edge.setScore(edge.score() + deposit);
                edge.setLastUpdatedBucket(bucket);
            } else {
                long age = edge.lastUpdatedBucket() - bucket;
                edge.setScore(edge.score() + deposit * Math.pow(1.0 - config.decayPerBucket(), age));
            }
            edge.incrementRawCount();
        }

        prune(space, latestBucket);
        space.incrementEventCounter(events.size());
        pruneModulations(space);
    }

    public void applyModulations(SpaceState space, List<Modulation> modulations) {
        long currentCount = space.eventCounter();
        for (Modulation mod : modulations) {
            if (Math.abs(mod.attention() - 1.0) < 1e-9) {
                space.removeModulation(mod.entity());
            } else {
                Modulation resolved = new Modulation(
                    mod.entity(), mod.attention(), mod.decay(), currentCount
                );
                space.putModulation(resolved);
            }
        }
    }

    public List<FocusItem> focus(SpaceState space, int k, long currentBucket) {
        Map<String, Double> nodeScores = new HashMap<>();

        for (var entry : space.edges().entrySet()) {
            EdgeState edge = entry.getValue();
            double decayed = decayedScore(edge, currentBucket, space.config().decayPerBucket());

            nodeScores.merge(edge.src(), decayed, Double::sum);
            nodeScores.merge(edge.dst(), decayed, Double::sum);
        }

        return nodeScores.entrySet().stream()
            .map(e -> {
                double modulated = e.getValue() * effectiveAttention(space, e.getKey());
                return new FocusItem(e.getKey(), modulated);
            })
            .filter(item -> item.score() > 0)
            .sorted()
            .limit(k)
            .toList();
    }

    public List<NextHopItem> next(SpaceState space, String src, int k, long currentBucket) {
        List<EdgeKey> outgoing = space.getOutgoing(src);
        if (outgoing.isEmpty()) {
            return List.of();
        }

        return outgoing.stream()
            .map(key -> {
                EdgeState edge = space.getEdge(key);
                double decayed = decayedScore(edge, currentBucket, space.config().decayPerBucket());
                double modulated = decayed * effectiveAttention(space, key.dst());
                return new NextHopItem(key.dst(), modulated);
            })
            .filter(item -> item.score() > 0)
            .sorted()
            .limit(k)
            .toList();
    }

    public PathwayResult pathways(SpaceState space, String start, int ants, int maxSteps,
        int k, Long seed, long currentBucket) {
        Random rng = seed != null ? new Random(seed) : new Random();
        double alpha = space.config().alpha();
        Map<List<String>, Integer> pathCounts = new HashMap<>();
        Map<String, Integer> entityCounts = new HashMap<>();

        for (int ant = 0; ant < ants; ant++) {
            List<String> path = new ArrayList<>();
            String current = start;
            path.add(current);

            for (int step = 0; step < maxSteps; step++) {
                List<EdgeKey> outgoing = space.getOutgoing(current);
                if (outgoing.isEmpty()) {
                    break;
                }

                List<Double> weights = new ArrayList<>(outgoing.size());
                double totalWeight = 0;
                for (EdgeKey key : outgoing) {
                    EdgeState edge = space.getEdge(key);
                    double raw = decayedScore(edge, currentBucket, space.config().decayPerBucket());
                    double modulated = raw * effectiveAttention(space, key.dst());
                    double w = Math.pow(Math.max(modulated, 0), alpha);
                    weights.add(w);
                    totalWeight += w;
                }

                if (totalWeight <= 0) {
                    break;
                }

                double r = rng.nextDouble() * totalWeight;
                double cumulative = 0;
                int chosen = 0;
                for (int i = 0; i < weights.size(); i++) {
                    cumulative += weights.get(i);
                    if (r <= cumulative) {
                        chosen = i;
                        break;
                    }
                }

                current = outgoing.get(chosen).dst();
                path.add(current);
                entityCounts.merge(current, 1, Integer::sum);
            }

            pathCounts.merge(path, 1, Integer::sum);
        }

        List<PathwayResult.Path> topPaths = pathCounts.entrySet().stream()
            .map(e -> new PathwayResult.Path(e.getKey(), (double) e.getValue() / ants))
            .sorted()
            .limit(k)
            .toList();

        List<FocusItem> topEntities = entityCounts.entrySet().stream()
            .map(e -> new FocusItem(e.getKey(), (double) e.getValue() / ants))
            .sorted()
            .limit(k)
            .toList();

        return new PathwayResult(topPaths, topEntities);
    }

    // --- Snapshot support ---

    public SpaceSnapshot snapshot(SpaceState space, long currentBucket) {
        List<SpaceSnapshot.EdgeData> edgeData = space.edges().values().stream()
            .map(es -> {
                double decayed = decayedScore(es, currentBucket, space.config().decayPerBucket());
                return new SpaceSnapshot.EdgeData(
                    es.src(), es.dst(), decayed, currentBucket, es.rawCount()
                );
            })
            .toList();

        List<SpaceSnapshot.ModulationData> modData = space.modulations().values().stream()
            .filter(m -> !m.isNeutral(space.eventCounter(), 0.001))
            .map(m -> new SpaceSnapshot.ModulationData(
                m.entity(), m.attention(), m.decay(), m.appliedAtEventCount()
            ))
            .toList();

        return new SpaceSnapshot(space.spaceId(), currentBucket, edgeData, modData, space.eventCounter());
    }

    public SpaceState restore(SpaceSnapshot snap, SpaceConfig config) {
        SpaceState space = new SpaceState(snap.spaceId(), config);
        for (SpaceSnapshot.EdgeData ed : snap.edges()) {
            EdgeKey key = new EdgeKey(ed.src(), ed.dst());
            EdgeState edge = space.getOrCreateEdge(key, ed.lastUpdatedBucket());
            edge.setScore(ed.score());
            edge.setLastUpdatedBucket(ed.lastUpdatedBucket());
        }
        if (snap.modulations() != null) {
            for (SpaceSnapshot.ModulationData md : snap.modulations()) {
                space.putModulation(new Modulation(
                    md.entity(), md.attention(), md.decay(), md.appliedAtEventCount()
                ));
            }
        }
        space.incrementEventCounter((int) snap.eventCounter());
        return space;
    }

    // --- Internal helpers ---

    static void applyDecay(EdgeState edge, long currentBucket, double decayPerBucket) {
        long delta = currentBucket - edge.lastUpdatedBucket();
        if (delta > 0) {
            edge.setScore(edge.score() * Math.pow(1.0 - decayPerBucket, delta));
        }
    }

    static double decayedScore(EdgeState edge, long currentBucket, double decayPerBucket) {
        long delta = currentBucket - edge.lastUpdatedBucket();
        if (delta <= 0) {
            return edge.score();
        }
        return edge.score() * Math.pow(1.0 - decayPerBucket, delta);
    }

    private double effectiveAttention(SpaceState space, String entity) {
        Modulation mod = space.modulations().get(entity);
        if (mod == null) {
            return 1.0;
        }
        return mod.effectiveAttention(space.eventCounter());
    }

    private void pruneModulations(SpaceState space) {
        List<String> toRemove = space.modulations().entrySet().stream()
            .filter(e -> e.getValue().isNeutral(space.eventCounter(), 0.001))
            .map(Map.Entry::getKey)
            .toList();
        toRemove.forEach(space::removeModulation);
    }

    private void prune(SpaceState space, long currentBucket) {
        SpaceConfig config = space.config();
        double decayPerBucket = config.decayPerBucket();
        double minScore = config.minScoreToKeep();

        // Phase 1: drop edges below minimum score threshold
        List<EdgeKey> toRemove = new ArrayList<>();
        for (var entry : space.edges().entrySet()) {
            double decayed = decayedScore(entry.getValue(), currentBucket, decayPerBucket);
            if (decayed < minScore) {
                toRemove.add(entry.getKey());
            }
        }
        toRemove.forEach(space::removeEdge);

        // Phase 2: if still above cap, evict lowest-score edges
        if (space.edgeCount() > config.maxEdges()) {
            List<Map.Entry<EdgeKey, EdgeState>> sorted = space.edges().entrySet().stream()
                .sorted(Comparator.comparingDouble(
                    e -> decayedScore(e.getValue(), currentBucket, decayPerBucket)))
                .toList();

            int toEvict = space.edgeCount() - config.maxEdges();
            for (int i = 0; i < toEvict && i < sorted.size(); i++) {
                space.removeEdge(sorted.get(i).getKey());
            }
        }
    }
}
