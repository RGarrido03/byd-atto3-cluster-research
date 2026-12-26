FROM arm64v8/debian:bookworm-slim
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
  ca-certificates curl xz-utils make gcc libc6-dev gcc-arm-linux-gnueabihf libc6-dev-armhf-cross \
  linux-libc-dev-armhf-cross bison flex libssl-dev libelf-dev bc cpio gzip kmod e2fsprogs \
  rsync dosfstools mtools && rm -rf /var/lib/apt/lists/*
