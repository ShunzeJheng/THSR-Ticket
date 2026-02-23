# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Taiwan High Speed Rail (THSR) ticket booking CLI tool. Automates the booking flow via direct HTTP requests to the THSR website, bypassing browser rendering for faster operation.

## Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Run the application
python thsr_ticket/main.py
# Or install and run via entry point:
pip install -e .
thsr-ticket

# Run all checks and tests
make all

# Linting (all three must pass)
make check           # runs mypy, flake8, pylint
make check-mypy      # type checking (strict: disallow_untyped_defs)
make check-flake     # style checking
make check-pylint    # code analysis

# Tests
make test                                    # all tests
python -m pytest thsr_ticket/unittest        # all tests
python -m pytest thsr_ticket/unittest/model/test_booking_form.py  # single file
python -m pytest thsr_ticket/unittest/model/test_booking_form.py::TestBookingForm::test_valid_model -v  # single test
```

## Architecture

The codebase follows an MVC-like pattern for a multi-step booking wizard:

```
thsr_ticket/
├── controller/          # Flow orchestration (one per booking step)
│   ├── booking_flow.py      # Main orchestrator: FirstPage → ConfirmTrain → ConfirmTicket → Result
│   ├── first_page_flow.py   # Step 1: Station/date/time selection, captcha
│   ├── confirm_train_flow.py # Step 2: Train selection from available options
│   └── confirm_ticket_flow.py # Step 3: Personal info (ID, phone)
├── model/
│   ├── web/             # Pydantic models for form parameters (BookingModel, ConfirmTrainModel, ConfirmTicketModel)
│   ├── json/            # Response models for THSR REST API (unused in main flow)
│   └── db.py            # TinyDB-based history storage (Record, ParamDB)
├── view/                # CLI output formatters
├── view_model/          # HTML response parsers (BeautifulSoup → domain objects)
├── remote/
│   └── http_request.py  # Session-based HTTP client (maintains JSESSIONID)
└── configs/
    ├── web/             # Form schemas, HTML element selectors, enums (StationMapping, TicketType)
    └── common.py        # Constants (AVAILABLE_TIME_TABLE, MAX_TICKET_NUM)
```

**Data Flow**: User input → Pydantic model (validation) → HTTP POST → HTML response → BeautifulSoup parser → View output

**Key constraint**: Uses `pydantic<2.0` due to `allow_population_by_field_name` config.

## Lint Configuration

- **mypy**: `.config/mypy.ini` - Python 3.8, strict typing enabled
- **flake8**: `.config/flake`
- **pylint**: `.config/pylintrc` - max-line-length=120, ignores `main.py,json,rest,configs`
