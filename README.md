<div align="center">

<img src="property_pro/public/images/propertypro-logo.svg" width="72" alt="PropertyPro logo">

# PropertyPro

**Real estate and rental management on ERPNext**

Properties · Units · Leases · Rent Invoicing · Security Deposits · Maintenance · Owner Payouts · Tenant & Owner Portals

![Frappe](https://img.shields.io/badge/Frappe-v14%20%7C%20v15%20%7C%20v16-0089FF?logo=frappe&logoColor=white)
![ERPNext](https://img.shields.io/badge/ERPNext-v14%20%7C%20v15%20%7C%20v16-2F9E44)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow)

</div>

---

PropertyPro runs a rental portfolio end to end: buildings and units, tenants and leases, monthly rent, deposits, repairs, and paying the owners. It is built on **ERPNext**, so rent goes out as real **Sales Invoices**, collections come in through **Payment Entries**, and deposits and owner payouts post **Journal Entries**. Your general ledger, receivables and payables stay correct without a second set of books.

## Table of contents

- [Features](#features)
- [How the money flows](#how-the-money-flows)
- [Modules and DocTypes](#modules-and-doctypes)
- [Installation](#installation)
- [Getting started](#getting-started)
- [Roles and permissions](#roles-and-permissions)
- [Tenant and owner portals](#tenant-and-owner-portals)
- [Reports and dashboard](#reports-and-dashboard)
- [Automation](#automation)
- [ERPNext integration](#erpnext-integration)
- [API](#api)
- [Running tests](#running-tests)
- [Project structure](#project-structure)
- [Technical highlights](#technical-highlights)
- [Roadmap](#roadmap)
- [Screenshots](#screenshots)
- [License](#license)

## Features

### Portfolio
- Properties with an owner, address, amenities and a management fee percentage.
- Units named from the property code (`SKY-A101`), with type, floor, area, bedrooms and market rent.
- **Bulk unit creation**: generate `A101` to `A140` in one dialog, with a live preview.
- Live occupancy figures on every property, kept current as leases start and end.

### Leasing
- Lease contracts with monthly, quarterly, half-yearly or yearly billing.
- **Rent schedule generated automatically**, anchored to the start date so billing never drifts (Jan 31 → Feb 28 → Mar 31). A short final period is prorated by days.
- **Annual rent escalation** compounding on every lease anniversary.
- Additional monthly charges (parking, service charge, utilities), each billed under its own item.
- **Double-booking protection**: a unit can't be leased twice for overlapping dates, including leases that were renewed or terminated.
- **One-click renewal**: drafts the next lease starting the day after this one ends, with the escalation applied.
- **Lease termination**: cancels unbilled rent after the exit date, prorates the final period, prepares the deposit refund, and frees the unit on the right day. Cancelling a termination restores everything.

### Money
- Rent invoices raised automatically a set number of days before each due date, submitted, and emailed to the tenant with the PDF attached.
- Payment status (Unpaid, Partly Paid, Paid, Overdue) on every rent period, synced from ERPNext payments, credit notes and journal entries.
- **Late fees**: fixed or percentage, applied once per overdue period after a grace period.
- **Security deposits**: receipts and refunds with itemised deductions, each posting a Journal Entry to a deposit liability account. A refund can never exceed what is held.
- **Owner statements**: rent collected through Payment Entries in the period, minus the management fee and the repairs charged to the owner, then a Journal Entry crediting the owner as a Supplier. The same payment or repair can never be settled twice.

### Maintenance
- Requests raised from the desk or the tenant portal, with category, priority and photo.
- **SLA deadlines per priority** (urgent, high, medium, low), with breach flags and an email alert to the manager.
- Auto-assignment from the category's default technician, plus a ToDo in their inbox.
- Cost lines, with each repair charged to the owner, the tenant or management. Tenant recharges become a Sales Invoice in one click.
- Status emails to the tenant, and a star rating once the job is done.

### Desk experience
- **Occupancy Board**: every unit as a colour-coded tile, grouped by property and floor, with flags for leases ending soon, open repairs and unpaid rent. Click a tile to open the lease or start a new one.
- A workspace with 6 number cards, 4 charts, shortcuts and every report.
- Three print formats: Lease Agreement, Owner Statement and Deposit Receipt.

## How the money flows

```mermaid
flowchart LR
    T[Tenant] -->|signs| L[Lease Contract]
    U[Property Unit] --> L
    L -->|schedule rows| R[Rent periods]
    R -->|daily job| SI[ERPNext Sales Invoice]
    SI -->|tenant pays| PE[ERPNext Payment Entry]
    PE -->|status sync| R
    R -->|overdue + grace| LF[Late fee invoice]
    L --> SD[Security Deposit]
    SD -->|Journal Entry| GL[(General Ledger)]
    PE --> OS[Owner Statement]
    MR[Maintenance Request] -->|owner-borne cost| OS
    OS -->|Journal Entry, owner as Supplier| GL
    MR -->|tenant-borne cost| SI
```

## Modules and DocTypes

| Module | DocTypes |
| --- | --- |
| **Property Setup** | Property Settings *(single)*, Property, Property Unit, Property Owner, Unit Type, Amenity, Property Amenity *(child)* |
| **Leasing** | Tenant, Lease Contract *(submittable)*, Lease Charge *(child)*, Lease Rent Schedule *(child)*, Security Deposit *(submittable)*, Security Deposit Deduction *(child)*, Lease Termination *(submittable)* |
| **Property Maintenance** | Maintenance Request, Maintenance Category, Maintenance Cost Item *(child)* |
| **Owner Accounting** | Owner Statement *(submittable)*, Owner Statement Income *(child)*, Owner Statement Expense *(child)* |

There are 20 DocTypes in all. PropertyPro also adds a collapsible **Property** section to ERPNext's Sales Invoice (lease, property, unit, rent period, late-fee flag and maintenance request), so every rent invoice can be traced back to its lease.

## Installation

Use the branch that matches your bench:

| Branch | Frappe and ERPNext | Python |
|---|---|---|
| [`version-16`](https://github.com/usama425/property_pro/tree/version-16) | v16 | 3.14 |
| [`version-15`](https://github.com/usama425/property_pro/tree/version-15) | v15 | 3.10 or newer |
| [`version-14`](https://github.com/usama425/property_pro/tree/version-14) | v14 | 3.10 or newer |

Requires Frappe and ERPNext, v14, v15 or v16.

```bash
cd ~/frappe-bench
# get the app (the branch must match your Frappe version)
bench get-app https://github.com/usama425/property_pro --branch version-14

# install on a site that already has ERPNext
bench --site your-site.local install-app property_pro
bench --site your-site.local migrate
bench build --app property_pro
```

The installer creates:

- the roles (Property Manager, Leasing Agent, Maintenance Technician, Tenant, Property Owner)
- starter unit types, amenities and maintenance categories
- the custom fields on Sales Invoice

If ERPNext already has a company, the installer also creates the service items (Rent, Late Payment Fee, Maintenance Recharge) and three ledger accounts (Tenant Security Deposits, Security Deposit Deductions, Owner Payouts), and fills in Property Settings.

## Getting started

1. **Property Settings**: pick the company and click **Create Default Items & Accounts** (only needed if you installed before running the ERPNext setup wizard). Adjust the invoicing window, late-fee defaults and SLA hours.
2. **Property Owner** → **Property**: create the owner and the building, then use **Add Units** to generate the units.
3. **Tenant**: add the tenant. A matching ERPNext Customer is created automatically.
4. **Lease Contract**: choose the unit, dates and rent. Save to see the rent schedule, then submit. Rent that is already due is invoiced straight away.
5. **Security Deposit**: from the lease, click **Actions → Record Deposit**.
6. Record tenant payments in ERPNext as usual (**Payment Entry** against the rent invoice). The lease updates by itself.
7. At month end, create an **Owner Statement**, click **Get Details**, review and submit.

## Roles and permissions

| Role | Access |
| --- | --- |
| Property Manager | Everything, including settings |
| Leasing Agent | Tenants, leases, deposits, terminations; read-only properties and units |
| Maintenance Technician | Only the maintenance requests assigned to them |
| Accounts Manager / User (ERPNext) | Deposits and owner statements; read-only leases |
| Tenant *(portal)* | Their own tenant record, leases, deposits, invoices and maintenance requests |
| Property Owner *(portal)* | Their own properties, units and submitted statements |

Row-level rules are enforced with `permission_query_conditions` and `has_permission` hooks, so list views, reports, links and PDF downloads all respect them.

## Tenant and owner portals

Invite a tenant or owner from their record (**Invite to Portal**). They log in to a website account with no desk access.

| Page | Who | What |
| --- | --- | --- |
| `/my-lease` | Tenant | Current and past leases, the rent schedule with live payment status, invoice and lease PDFs, deposit held |
| `/maintenance-requests` | Tenant | Raise a request for their unit, follow its status, rate the repair |
| `/owner-statements` | Property Owner | Occupancy for each property, statements with PDF download |

## Reports and dashboard

| Report | What it shows |
| --- | --- |
| **Occupancy Summary** | Units per property by status, occupancy %, contracted rent against market rent, and vacancy loss, with a stacked chart |
| **Rent Roll** | Every unit under lease on a date: tenant, term, days left, current escalated rent, deposit held and outstanding |
| **Tenant Aging** | Outstanding rent per tenant in Not Due / 0-30 / 31-60 / 61-90 / 90+ day buckets |
| **Lease Expiry** | Leases ending within N days and whether a renewal has been started |
| **Maintenance Analysis** | Requests by category, property, priority or technician: SLA compliance, average resolution time, cost and rating |

The **PropertyPro** workspace has:

- **Number cards:** total, occupied and vacant units, active leases, open maintenance requests, rent outstanding
- **Charts:** units by status, units by property, maintenance by category, monthly maintenance trend

## Automation

| Job | Schedule | What it does |
| --- | --- | --- |
| `generate_rent_invoices` | Daily | Raises invoices for rent due within the invoicing window |
| `sync_rent_schedule_status` | Daily | Marks unpaid periods as Overdue once the due date passes |
| `apply_late_fees` | Daily | One late-fee invoice per overdue period after the grace days |
| `update_lease_statuses` | Daily | Expires finished leases and moves units between Reserved, Occupied and Vacant |
| `send_renewal_alerts` | Daily | Emails the manager and tenant N days before a lease ends (once) |
| `flag_overdue_maintenance` | Hourly | Flags SLA breaches and emails the manager |

Each job handles one lease or record at a time and commits as it goes, so one bad record is logged and skipped instead of stopping the run.

## ERPNext integration

| PropertyPro event | ERPNext document |
| --- | --- |
| Tenant created | Customer |
| Property Owner created | Supplier |
| Rent period due | Sales Invoice (rent item plus one line per charge) |
| Rent overdue past grace | Sales Invoice (late fee) |
| Repair charged to tenant | Sales Invoice (maintenance recharge) |
| Deposit received / refunded | Journal Entry (bank ↔ deposit liability, deductions to income) |
| Owner statement submitted | Journal Entry (payout expense → owner payable) |

Payment Entry, Journal Entry and credit-note events feed back into the rent schedule through `doc_events`. Cancelling or deleting a rent invoice frees its period so it can be billed again.

## API

All endpoints are in `property_pro/api.py` and need a logged-in user.

| Method | Purpose |
| --- | --- |
| `get_occupancy_board(property, unit_type)` | Units grouped by property, with lease, rent, dues and open requests |
| `submit_maintenance_request(property_unit, subject, description, category)` | Tenant raises a request (POST) |
| `rate_maintenance_request(name, rating, feedback)` | Tenant rates a resolved request (POST) |
| `download_invoice(name)` | Rent invoice PDF, limited to the tenant's own invoices |
| `download_document(doctype, name)` | Lease, deposit receipt or owner statement PDF, subject to permission rules |

## Running tests

```bash
bench --site your-site.local set-config allow_tests true
bench --site your-site.local run-tests --app property_pro
```

`tests/test_rent_schedule.py` covers the billing maths:

- period anchoring
- quarterly billing with charges
- proration
- compounding escalation
- termination proration
- late fees
- charge splitting
- rent status rules
- aging buckets

DocType tests cover unit naming and duplicates, abbreviation rules, bulk unit creation, lease schedule generation and validation, and maintenance SLA, costs and status handling.

## Project structure

```
property_pro/
├── hooks.py                  # doc events, scheduler, permissions, portal, jinja
├── install.py                # roles, starter data, Sales Invoice custom fields
├── api.py                    # occupancy board, portal actions, PDF downloads
├── tasks.py                  # scheduled jobs
├── notifications.py          # rent invoice, renewal, maintenance and SLA emails
├── utils/
│   ├── schedule.py           # pure rent maths (schedule, escalation, proration, late fees)
│   ├── billing.py            # invoice ⇄ rent schedule sync, billing runs
│   ├── erpnext.py            # customers, suppliers, Sales Invoices, Journal Entries
│   ├── occupancy.py          # unit status, overlap checks, occupancy figures
│   ├── permissions.py        # row-level rules for tenants, owners and technicians
│   ├── portal.py             # portal invitations and user lookups
│   └── settings.py, jinja.py
├── property_setup/           # Property, Unit, Owner, Settings, Occupancy Board page, workspace
├── leasing/                  # Tenant, Lease, Deposit, Termination, reports, print formats
├── property_maintenance/     # Maintenance Request and Category, analysis report
├── owner_accounting/         # Owner Statement, print format
├── www/                      # tenant and owner portal pages
├── templates/emails/         # email templates
└── tests/                    # rent maths tests and factories
```

## Technical highlights

- **Accounting stays in ERPNext.** PropertyPro never keeps its own ledger. It creates standard Sales Invoices and Journal Entries and reads payment status back from them.
- **Pure, tested billing core.** All rent maths lives in `utils/schedule.py` with no database access, so the tricky date and rounding cases are unit tested.
- **Safe billing runs.** Each invoice is created inside a database savepoint, so one failure can't roll back the others, and scheduled jobs commit per record.
- **Effective-date occupancy.** A unit stays occupied until a terminated lease's exit date, and a renewal is protected against overlapping the lease before it.
- **Works before setup.** Install on a fresh site and the app still loads. Customers, suppliers, items and accounts are created lazily, and actions that need them explain exactly what to configure.
- **Cancel-safe.** Cancelling an invoice, deposit, termination or statement reverses its side effects (schedule rows, journal entries, deposit balance, unit status).

## Roadmap

- Online rent payment from the tenant portal through a payment gateway
- Utility meter readings with consumption-based billing
- Owner portal payout history linked to bank payments
- Lease document e-signature
- Mobile-friendly inspection checklists with photos at move-in and move-out

## Screenshots

> Add screenshots of the Occupancy Board, a Lease Contract with its rent schedule, the tenant portal and the Owner Statement print format.

## Contributing

Bug reports, ideas and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the development setup, code style and how to run the tests, and use the [issue forms](https://github.com/usama425/property_pro/issues/new/choose) to report a bug or request a feature.

Security problems should be reported privately as described in [SECURITY.md](SECURITY.md).

## License

MIT. See [license.txt](license.txt).
