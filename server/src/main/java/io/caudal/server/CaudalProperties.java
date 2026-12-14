package io.caudal.server;

import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "caudal")
public record CaudalProperties(
    long bucketSizeSeconds,
    int maxNodes,
    int maxEdges,
    double minScoreToKeep,
    double decayPerBucket,
    Duration halfLife,
    double depositScale,
    double alpha,
    long snapshotIntervalSeconds,
    int snapshotsToKeep,
    int walRetentionDays,
    DecayClock decayClock,
    Pathways pathways
) {

    /**
     * Which time decides an event's decay. {@code ARRIVAL} (the default) uses the time the
     * server received it, so client timestamps cannot change scores. {@code EVENT} uses the
     * event's own timestamp, never later than its arrival, which allows replaying or
     * backfilling past sessions. Events without a timestamp always use arrival time.
     */
    public enum DecayClock { ARRIVAL, EVENT }

    /**
     * The server's default decay per bucket: from {@code caudal.half-life} when it is set
     * (for example {@code 2m}), otherwise {@code caudal.decay-per-bucket}.
     */
    public double effectiveDecayPerBucket() {
        if (halfLife != null) {
            return io.caudal.core.SpaceConfig.decayPerBucketForHalfLife(
                    halfLife.toMillis() / 1000.0, bucketSizeSeconds);
        }
        return decayPerBucket;
    }

    public record Pathways(ModeConfig fast, ModeConfig balanced, ModeConfig deep) {

        public Pathways {
            if (fast == null) {
                fast = new ModeConfig(50, 4);
            }
            if (balanced == null) {
                balanced = new ModeConfig(200, 6);
            }
            if (deep == null) {
                deep = new ModeConfig(500, 10);
            }
        }

        public ModeConfig resolve(String mode) {
            return switch (mode) {
                case "fast" -> fast;
                case "deep" -> deep;
                default -> balanced;
            };
        }
    }

    public record ModeConfig(int ants, int maxSteps) {}

    public CaudalProperties {
        if (bucketSizeSeconds <= 0) {
            bucketSizeSeconds = 30;
        }
        if (maxNodes <= 0) {
            maxNodes = 10_000;
        }
        if (maxEdges <= 0) {
            maxEdges = 100_000;
        }
        if (minScoreToKeep <= 0) {
            minScoreToKeep = 1e-6;
        }
        if (halfLife != null && (halfLife.isNegative() || halfLife.isZero())) {
            throw new IllegalArgumentException("caudal.half-life must be positive");
        }
        if (decayPerBucket <= 0) {
            decayPerBucket = 0.0253;
        }
        if (depositScale <= 0) {
            depositScale = 1.0;
        }
        if (alpha <= 0) {
            alpha = 1.0;
        }
        if (snapshotIntervalSeconds <= 0) {
            snapshotIntervalSeconds = 300;
        }
        if (snapshotsToKeep <= 0) {
            snapshotsToKeep = 3;
        }
        if (walRetentionDays <= 0) {
            walRetentionDays = 7;
        }
        if (decayClock == null) {
            decayClock = DecayClock.ARRIVAL;
        }
        if (pathways == null) {
            pathways = new Pathways(null, null, null);
        }
    }
}
