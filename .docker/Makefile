# -------- Config (override on the CLI: make build IMAGE_NAME=other-name) --------
IMAGE_NAME ?= bash2yaml
B2G_VERSION ?= 1.0.0           # bash2yaml version to install in the image
TAG ?= $(B2G_VERSION)          # image tag; default to the same as B2G version
IMG := $(IMAGE_NAME):$(TAG)
LATEST := $(IMAGE_NAME):latest

# If you decide to DROP tini from the Dockerfile, you can still get proper signal handling
# by adding --init to docker run. See the 'run' target below.

# -------- Local build (single-arch) --------
.PHONY: build
build:
	docker build \
	  --build-arg B2G_VERSION=$(B2G_VERSION) \
	  -t $(IMG) \
	  -f Dockerfile .

.PHONY: tag-latest
tag-latest: build
	docker tag $(IMG) $(LATEST)

# Convenience run wrapper (mount PWD, keep file ownership)
# On Windows Git Bash/MSYS2, id -u/-g may not exist; remove --user if needed.
.PHONY: run
run:
	docker run --rm -it \
	  --user "$$(id -u 2>/dev/null || echo 0):$$(id -g 2>/dev/null || echo 0)" \
	  -v "$$PWD":/work -w /work \
	  --init \
	  $(IMG) --help

# -------- Clean local artifacts --------
.PHONY: clean
clean:
	- docker rmi $(IMG) 2>/dev/null || true
	- docker rmi $(LATEST) 2>/dev/null || true
