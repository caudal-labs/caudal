package io.caudal.server.controller;

import io.caudal.core.SpaceConfig;
import io.caudal.server.dto.DeleteSpaceResponse;
import io.caudal.server.dto.SpaceSettings;
import io.caudal.server.dto.SpaceSettingsRequest;
import io.caudal.server.persistence.PersistenceService;
import io.caudal.server.service.SpaceManager;
import java.time.Instant;
import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1")
public class SpaceController {

    /** Shortest and longest half-life a space can have: one second and one year. */
    static final double MIN_HALF_LIFE_SECONDS = 1;
    static final double MAX_HALF_LIFE_SECONDS = 365.0 * 24 * 3600;

    private final SpaceManager spaceManager;
    private final PersistenceService persistence;

    public SpaceController(SpaceManager spaceManager, PersistenceService persistence) {
        this.spaceManager = spaceManager;
        this.persistence = persistence;
    }

    @DeleteMapping("/spaces/{id}")
    public ResponseEntity<?> deleteSpace(@PathVariable String id) {
        boolean hadSettings = spaceManager.halfLifeOverride(id) != null;
        boolean removed = spaceManager.deleteSpace(id);
        if (!removed && !hadSettings) {
            return ResponseEntity.status(404).body(Map.of("error", "Space not found: " + id));
        }
        persistence.deleteSpaceData(id);
        return ResponseEntity.ok(new DeleteSpaceResponse(id, Instant.now().toString()));
    }

    @GetMapping("/spaces/{id}/settings")
    public ResponseEntity<SpaceSettings> getSettings(@PathVariable String id) {
        return ResponseEntity.ok(settingsOf(id));
    }

    @PutMapping("/spaces/{id}/settings")
    public ResponseEntity<?> putSettings(@PathVariable String id, @RequestBody SpaceSettingsRequest body) {
        Double halfLife = body == null ? null : body.halfLifeSeconds();
        if (halfLife != null && !(halfLife >= MIN_HALF_LIFE_SECONDS && halfLife <= MAX_HALF_LIFE_SECONDS)) {
            return ResponseEntity.badRequest().body(Map.of("error",
                    "halfLifeSeconds must be between 1 and 31536000 (one year), or null for the server default"));
        }
        persistence.saveHalfLife(id, halfLife);
        spaceManager.setHalfLife(id, halfLife);
        return ResponseEntity.ok(settingsOf(id));
    }

    private SpaceSettings settingsOf(String id) {
        long bucketSize = spaceManager.clock().bucketSizeSeconds();
        SpaceConfig config = spaceManager.configFor(id);
        Double own = spaceManager.halfLifeOverride(id);
        double halfLife = own != null ? own : config.halfLifeSeconds(bucketSize);
        return new SpaceSettings(id, halfLife, config.decayPerBucket(), bucketSize,
                own != null ? "space" : "server");
    }
}
