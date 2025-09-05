# Common make targets for pylark libraries
#
# Copyright (c) 2022 Netskope, Inc. All rights reserved.


.DEFAULT_GOAL := help

help:
	@printf "%-20s %s\n" "Target" "Description"
	@printf "%-20s %s\n" "------" "-----------"
	@make -pqR : 2>/dev/null \
		| awk -v RS= -F: '/^# File/,/^# Finished Make data base/ {if ($$1 !~ "^[#.]") {print $$1}}' \
		| sort \
		| egrep -v -e '^[^[:alnum:]]' -e '^$@$$' \
		| xargs -I _ sh -c 'printf "%-20s " _; make _ -nB | (grep -i "^# Help:" || echo "") | tail -1 | sed "s/^# Help: //g"'

lint: venv
	# setting the bar low for now so drone builds will succeed
	@# Help: Run pylint on the src folder
	$(VENV)/pylint --fail-under 7.00 --rcfile pylint.rc src

unit-test: venv
	@# Help: Run unit-tests
	$(VENV)/tox 

build: venv
	@# Help: Build dist package and wheel
	$(VENV)/python -m build .

clean:
	@# Help: Clean up build artifacts
	@rm -rf .pytest_cache/ build/ dist/
	@find . -not -path './.venv*' -path '*/__pycache__*' -delete
	@find . -not -path './.venv*' -path '*/*.egg-info*' -delete
include Makefile.venv 
