package io.caudal.server.persistence;

import io.caudal.server.dto.EventRequest;
import java.time.Instant;

/** One logged event and the time the server received it. */
public record WalEntry(EventRequest.EventItem event, Instant arrivedAt) {}
