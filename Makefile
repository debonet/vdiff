
PYTHON ?= python3

.PHONY: test
test:
	$(PYTHON) -m pytest $(ARGS)

.PHONY: validate
validate:
	concord validate $(ARGS)

.PHONY: spec-coverage
spec-coverage:
	PYTHON=$(PYTHON) concord spec-coverage $(ARGS)
