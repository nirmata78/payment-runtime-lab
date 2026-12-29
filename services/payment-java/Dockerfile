# Built from the root of the repo, because the models are generated from api/v1/openapi.yaml.
# Both images are pinned by digest, because Docker Hub rebuilds a version tag when its base image changes.
FROM eclipse-temurin:25.0.5.1_2-jdk-noble@sha256:4b8048a40721206a8880e8cd3a6a699fb3d94be4afb5c8ff587bbd8b303149a1 AS build
WORKDIR /src/services/payment-java
COPY services/payment-java/gradlew services/payment-java/*.kts ./
COPY services/payment-java/gradle gradle
COPY services/payment-java/openapi openapi
COPY services/payment-java/src/main src/main
COPY api/v1/openapi.yaml /src/api/v1/
RUN --mount=type=cache,target=/root/.gradle ./gradlew --no-daemon --console=plain installDist

FROM eclipse-temurin:25.0.5.1_2-jre-noble@sha256:e1f573688f5faf6da5726c0edc3a52bfd8b160f512532ba3aa5a37a79d5c9ffb
COPY --from=build /src/services/payment-java/build/install/payment-java/lib /app
USER nobody
# The default, 127.0.0.1, can't be reached from outside the container.
ENV HTTP_HOST=0.0.0.0
# The JVM reads this variable itself, so that M3 can try another collector on the same image. ADR-0001 explains
# the flags: they fit a container with 512 MB.
ENV JDK_JAVA_OPTIONS="-Xmx320m -XX:+UseZGC -XX:+UseCompactObjectHeaders"
EXPOSE 8082
# The image has no curl or wget, but Bash can open a connection itself.
HEALTHCHECK --interval=10s --timeout=2s --start-period=30s --start-interval=250ms \
  CMD ["bash", "-c", "exec 3<>/dev/tcp/127.0.0.1/8082 && printf 'GET /healthz HTTP/1.0\\r\\n\\r\\n' >&3 && grep -q '^HTTP/1.1 200 ' <&3"]
ENTRYPOINT ["java", "-cp", "/app/*", "io.github.nirmata78.payment.Main"]
