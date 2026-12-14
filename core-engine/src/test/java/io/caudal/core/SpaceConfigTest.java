package io.caudal.core;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.assertj.core.api.Assertions.within;

import org.junit.jupiter.api.Test;

class SpaceConfigTest {

    @Test
    void halfLife_convertsToDecayPerBucketAndBack() {
        double d = SpaceConfig.decayPerBucketForHalfLife(120, 30);
        assertThat(d).isCloseTo(0.1591, within(1e-4));
        assertThat(SpaceConfig.DEFAULT.withDecayPerBucket(d).halfLifeSeconds(30)).isCloseTo(120, within(1e-9));
    }

    @Test
    void defaultDecay_isAboutThirteenAndAHalfMinutes() {
        assertThat(SpaceConfig.DEFAULT.halfLifeSeconds(30) / 60).isCloseTo(13.5, within(0.1));
    }

    @Test
    void halfLife_ofOneBucket_halvesEachBucket() {
        assertThat(SpaceConfig.decayPerBucketForHalfLife(30, 30)).isCloseTo(0.5, within(1e-12));
    }

    @Test
    void halfLife_mustBePositive() {
        assertThatThrownBy(() -> SpaceConfig.decayPerBucketForHalfLife(0, 30))
                .isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> SpaceConfig.decayPerBucketForHalfLife(Double.NaN, 30))
                .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void withDecayPerBucket_keepsTheOtherSettings() {
        SpaceConfig changed = SpaceConfig.DEFAULT.withDecayPerBucket(0.2);
        assertThat(changed.decayPerBucket()).isEqualTo(0.2);
        assertThat(changed.maxEdges()).isEqualTo(SpaceConfig.DEFAULT.maxEdges());
        assertThat(changed.alpha()).isEqualTo(SpaceConfig.DEFAULT.alpha());
    }
}
