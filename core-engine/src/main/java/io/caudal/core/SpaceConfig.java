package io.caudal.core;

public record SpaceConfig(
    int maxNodes,
    int maxEdges,
    double minScoreToKeep,
    double decayPerBucket,
    double depositScale,
    double alpha
) {

    public static final SpaceConfig DEFAULT = new SpaceConfig(
        10_000,     // maxNodes
        100_000,    // maxEdges
        1e-6,       // minScoreToKeep
        0.0253,     // decayPerBucket (2.53% decay per 30s bucket)
        1.0,        // depositScale
        1.0         // alpha (pathways exponent)
    );

    public SpaceConfig {
        if (maxNodes <= 0) {
            throw new IllegalArgumentException("maxNodes must be positive");
        }
        if (maxEdges <= 0) {
            throw new IllegalArgumentException("maxEdges must be positive");
        }
        if (decayPerBucket < 0 || decayPerBucket > 1) {
            throw new IllegalArgumentException("decayPerBucket must be in [0,1]");
        }
        if (depositScale <= 0) {
            throw new IllegalArgumentException("depositScale must be positive");
        }
        if (alpha <= 0) {
            throw new IllegalArgumentException("alpha must be positive");
        }
    }

    /**
     * The decay per bucket that halves a score in {@code halfLifeSeconds}:
     * {@code 1 - 0.5^(bucketSizeSeconds / halfLifeSeconds)}.
     */
    public static double decayPerBucketForHalfLife(double halfLifeSeconds, long bucketSizeSeconds) {
        if (!(halfLifeSeconds > 0) || Double.isInfinite(halfLifeSeconds)) {
            throw new IllegalArgumentException("halfLifeSeconds must be positive");
        }
        if (bucketSizeSeconds <= 0) {
            throw new IllegalArgumentException("bucketSizeSeconds must be positive");
        }
        return 1.0 - Math.pow(0.5, bucketSizeSeconds / halfLifeSeconds);
    }

    /** The time, in seconds, after which this config's decay halves a score. */
    public double halfLifeSeconds(long bucketSizeSeconds) {
        if (decayPerBucket <= 0) {
            return Double.POSITIVE_INFINITY;
        }
        if (decayPerBucket >= 1) {
            return 0;
        }
        return bucketSizeSeconds * Math.log(0.5) / Math.log(1.0 - decayPerBucket);
    }

    /** A copy of this config with another decay per bucket. */
    public SpaceConfig withDecayPerBucket(double newDecayPerBucket) {
        return new SpaceConfig(maxNodes, maxEdges, minScoreToKeep, newDecayPerBucket, depositScale, alpha);
    }
}
