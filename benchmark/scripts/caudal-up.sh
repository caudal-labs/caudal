#!/usr/bin/env bash
# Build the Caudal server jar from this repository and start it for the benchmark
# on http://localhost:${CAUDAL_PORT:-18080}, with the event clock on.
# Needs Docker only: Maven runs in a container.
set -euo pipefail
cd "$(dirname "$0")/../.."

if [[ "${REBUILD:-0}" == "1" || ! -f server/target/caudal-server.jar ]]; then
  # server/pom.xml does not bind spring-boot:repackage, so `package` alone builds a
  # jar without a main manifest. Install the modules, then repackage the server.
  docker run --rm -v "$PWD":/w -v caudal-m2:/root/.m2 -w /w maven:3.9-eclipse-temurin-21 \
    sh -c 'mvn -B -q -ntp -pl server -am install -DskipTests -Dcheckstyle.skip &&
           mvn -B -q -ntp -pl server package spring-boot:repackage -DskipTests -Dcheckstyle.skip'
  cp "$(ls server/target/caudal-server-*.jar | grep -v original | head -1)" server/target/caudal-server.jar
fi

cd benchmark
docker compose up -d --force-recreate caudal
for _ in $(seq 1 60); do
  if curl -fs "http://localhost:${CAUDAL_PORT:-18080}/actuator/health" >/dev/null; then
    echo "Caudal is up on http://localhost:${CAUDAL_PORT:-18080} (server default decay-per-bucket ${CAUDAL_DECAY_PER_BUCKET:-0.0253}; the benchmark sets each space's own half-life)"
    exit 0
  fi
  sleep 1
done
echo "Caudal did not start; see: docker compose -f benchmark/docker-compose.yml logs caudal" >&2
exit 1
