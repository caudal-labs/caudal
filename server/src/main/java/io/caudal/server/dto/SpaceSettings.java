package io.caudal.server.dto;

/**
 * How a space forgets. {@code halfLifeSeconds}: scores halve after this many seconds.
 * {@code source}: {@code space} when the space has its own half-life, {@code server} when
 * it uses the server default.
 */
public record SpaceSettings(
    String space,
    double halfLifeSeconds,
    double decayPerBucket,
    long bucketSizeSeconds,
    String source
) {}
