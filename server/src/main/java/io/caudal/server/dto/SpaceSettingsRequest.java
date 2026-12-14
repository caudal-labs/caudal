package io.caudal.server.dto;

/** {@code halfLifeSeconds}: the space's half-life, or null to use the server default. */
public record SpaceSettingsRequest(Double halfLifeSeconds) {}
