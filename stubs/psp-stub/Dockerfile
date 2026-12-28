# Both images are pinned by digest, because Docker Hub rebuilds a version tag when its base image changes.
FROM golang:1.27.5-alpine3.25@sha256:8a75a689dd0c842764e6df05ff6d8a06fd2c2824f3668352f747bef28e6b39fa AS build
WORKDIR /src
COPY go.mod *.go ./
RUN CGO_ENABLED=0 go build -o /psp-stub .

FROM alpine:3.25.1@sha256:deacde40308b959536d03736c06b3d40e090189155a25fe244ec5c606cf9dc2e
COPY --from=build /psp-stub /usr/local/bin/psp-stub
USER nobody
# The default, 127.0.0.1, can't be reached from outside the container.
ENV STUB_ADDR=:8080
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=2s --start-period=10s --start-interval=250ms \
  CMD ["wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8080/healthz"]
ENTRYPOINT ["psp-stub"]
