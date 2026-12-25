# Hard eval cases: evidence

The 32 cases `HC-001` to `HC-032` of `eval/sets/v2.jsonl` (T007, FR-001, FR-002, SC-002), with the source lines each
expected answer rests on. Quotes are verbatim from the document text; a quote never spans a line break of the source,
so a sentence that wraps is given as two quotes or cut at the line end. Paths are relative to `data/corpus`.

## Chained

| Id | Kind | Sources | Quoted facts |
|---|---|---|---|
| HC-001 | chained | `conduct/data-protection.md`, `workplace/remote-work.md` | `conduct/data-protection.md`: "payroll data and health information are Restricted."<br>`workplace/remote-work.md`: "Do not work with Restricted data in public places." |
| HC-002 | chained | `workplace/working-hours.md`, `onboarding/probation.md` | `workplace/working-hours.md`: "After probation, an employee may ask the manager for a compressed week of 4 days of 10 hours."<br>`onboarding/probation.md`: "The probation period is 6 months from the start date."; "The probation can be extended once, by up to 3 months" |
| HC-003 | chained | `workplace/remote-work.md`, `workplace/working-hours.md` | `workplace/remote-work.md`: "Remote days follow the core hours in the Working Hours Policy. Employees must be reachable during core hours."<br>`workplace/working-hours.md`: "hours, which are 10:00 to 15:00 local time." |
| HC-004 | chained | `conduct/disciplinary.md`, `pay/bonus.md` | `conduct/disciplinary.md`: "3. Final written warning. It stays active for 18 months."<br>`pay/bonus.md`: "The employee is not on a final written warning." |
| HC-005 | chained | `workplace/performance-review.md`, `conduct/disciplinary.md` | `workplace/performance-review.md`: "An employee with a rating of 1 is offered a performance improvement plan that lasts 60 days"; "If it is not met, the Disciplinary Procedure may apply."<br>`conduct/disciplinary.md`: "1. Verbal warning, recorded in writing. It stays active for 6 months." |
| HC-006 | chained | `conduct/conflict-of-interest.md`, `conduct/code-of-conduct.md`, `conduct/disciplinary.md` | `conduct/conflict-of-interest.md`: "Failing to declare a conflict is a breach of the Code of Conduct"<br>`conduct/code-of-conduct.md`: "A breach of the code can lead to disciplinary action, up to dismissal, in line with the Disciplinary Procedure."<br>`conduct/disciplinary.md`: "An employee may appeal against a written warning, a final written warning or a dismissal within 5 working days of" |
| HC-007 | chained | `pay/expenses.md`, `conduct/code-of-conduct.md` | `pay/expenses.md`: "Personal use is a breach of the Code of Conduct, and the employee must"; "repay the amount at once."<br>`conduct/code-of-conduct.md`: "A breach of the code can lead to disciplinary action, up to dismissal" |
| HC-008 | chained | `pay/relocation.pdf`, `pay/payroll.md` | `pay/relocation.pdf`: "A move to another country: lump sum of $12,000."; "The lump sum is paid in the first payroll after the move date and is taxed as salary."<br>`pay/payroll.md`: "Salaries are paid monthly, on the 25th of the month. When the 25th falls on a weekend or a public holiday, the salary"; "is paid on the last working day before it." |
| HC-009 | chained | `onboarding/offboarding.md`, `benefits/learning.md`, `pay/relocation.pdf` | `onboarding/offboarding.md`: "An outstanding learning or relocation repayment may"<br>`benefits/learning.md`: "If the company reimbursed more than $500 for one item and the employee resigns within 12 months of the reimbursement,"; "the employee must repay 100% of that amount."<br>`pay/relocation.pdf`: "If the employee leaves the company within 12 months of the payment, 100% of the lump sum must be"; "If the employee leaves between 12 and 24 months after the payment, 50% must be repaid."; "After 24 months nothing is repaid." |
| HC-010 | chained | `leave/bereavement.md`, `leave/unpaid.md` | `leave/bereavement.md`: "An employee who needs more time may combine bereavement leave with vacation days, or request unpaid leave under"<br>`leave/unpaid.md`: "Employees with at least 12 months of service may request unpaid leave."; "Unpaid leave may last up to 30 calendar days in any rolling 12-month period."; "With the approval of a director, a single leave can be extended to a maximum of 90 calendar days."; "The request needs the approval of the manager and of HR." |
| HC-011 | chained | `onboarding/first-week.md`, `benefits/retirement.md` | `onboarding/first-week.md`: "Every new employee has a buddy for the first 90 days."; "The retirement plan opens after 90 days of employment."<br>`benefits/retirement.md`: "enrolled automatically at a contribution rate of 3% of base salary, unless they opt out within 30 days of becoming" |
| HC-012 | chained | `benefits/learning.md`, `pay/expenses.md` | `benefits/learning.md`: "Every employee has a learning budget of $1,500 per calendar year."; "Pay first and claim the money back in the expense tool"<br>`pay/expenses.md`: "A director approves claims above $500."; "Approved claims are reimbursed within 10 business days of approval" |

## Wide

| Id | Kind | Sources | Quoted facts |
|---|---|---|---|
| HC-013 | wide | `benefits/learning.md`, `benefits/wellness.md`, `benefits/volunteering.pdf` | `benefits/learning.md`: "Every employee has a learning budget of $1,500 per calendar year."<br>`benefits/wellness.md`: "Every employee receives a wellness stipend of $600 per calendar year."<br>`benefits/volunteering.pdf`: "The company matches donations to registered charities 1 to 1, up to $500 per employee per calendar year." |
| HC-014 | wide | `benefits/learning.md`, `benefits/volunteering.pdf`, `leave/public-holidays.md` | `benefits/learning.md`: "Employees may take up to 5 paid study days per calendar year"<br>`benefits/volunteering.pdf`: "Every employee has 2 paid volunteer days (16 hours) per calendar year"<br>`leave/public-holidays.md`: "Each employee also receives 2 floating personal days per calendar year." |
| HC-015 | wide | `leave/carryover.md`, `benefits/volunteering.pdf`, `benefits/learning.md`, `benefits/wellness.md` | `leave/carryover.md`: "The standard cap is 5 days."; "Employees with 10 or more completed years of service on 31 December have a cap of 8 days."; "Carried-over days must be used by 31 March of the new year."<br>`benefits/volunteering.pdf`: "Volunteer days do not carry over to the next year."<br>`benefits/learning.md`: "Unused budget does not carry over to the next year."<br>`benefits/wellness.md`: "unused amounts do not carry over to the next year." |
| HC-016 | wide | `leave/parental.md`, `benefits/health-insurance.md`, `benefits/retirement.md` | `leave/parental.md`: "Give notice at least 8 weeks before the expected date of birth."<br>`benefits/health-insurance.md`: "For dependants (spouse, partner and children) the company pays 70% of the premium and the employee pays 30%."<br>`benefits/retirement.md`: "During paid leave the match continues." |
| HC-017 | wide | `onboarding/offboarding.md`, `benefits/retirement.md`, `benefits/learning.md` | `onboarding/offboarding.md`: "30 days for employees who are not managers,"<br>`benefits/retirement.md`: "67% vested after 2 years of service."<br>`benefits/learning.md`: "If the company reimbursed more than $500 for one item and the employee resigns within 12 months of the reimbursement,"; "the employee must repay 100% of that amount." |
| HC-018 | wide | `travel/booking.md`, `travel/per-diem.md`, `conduct/conflict-of-interest.md` | `travel/booking.md`: "Premium economy for flights of 6 hours or more."<br>`travel/per-diem.md`: "$85 per day for international trips."<br>`conduct/conflict-of-interest.md`: "Employees may accept a gift from a customer or supplier only when its value is $75 or less" |
| HC-019 | wide | `leave/vacation.md`, `pay/expenses.md`, `travel/booking.md`, `pay/overtime.md` | `leave/vacation.md`: "A vacation of more than 15 consecutive working days needs the approval of a director."<br>`pay/expenses.md`: "A director approves claims above $500."<br>`travel/booking.md`: "Trips of more than 10 consecutive days need"; "the approval of a director."<br>`pay/overtime.md`: "No employee may work more than 10 hours of overtime in a week without the approval of a director." |
| HC-020 | wide | `leave/sick.md`, `workplace/health-safety.md`, `pay/payroll.md` | `leave/sick.md`: "Tell your manager before your shift starts, or at the latest within 2 hours after the start of your shift."<br>`workplace/health-safety.md`: "Report every workplace injury, accident and near miss to the line manager and the safety officer within 24 hours."; "Report a serious injury immediately"<br>`pay/payroll.md`: "Report a suspected error to payroll within 60 days of the pay date." |
| HC-021 | wide | `workplace/performance-review.md`, `benefits/volunteering.pdf`, `conduct/code-of-conduct.md`, `leave/carryover.md` | `workplace/performance-review.md`: "Goals for the year are agreed with the manager by 31 January."<br>`benefits/volunteering.pdf`: "To claim the match, send the donation receipt in the expense tool by 31 January of the following year."<br>`conduct/code-of-conduct.md`: "Every employee must complete the code of conduct training and certify the code by 31 March each year."<br>`leave/carryover.md`: "Carried-over days must be used by 31 March of the new year." |
| HC-022 | wide | `conduct/data-protection.md`, `conduct/conflict-of-interest.md`, `leave/parental.md` | `conduct/data-protection.md`: "An employee may ask HR to see, correct or delete the personal data HR holds. HR answers within 30 days."<br>`conduct/conflict-of-interest.md`: "HR answers within 15 working days."<br>`leave/parental.md`: "HR confirms"; "the dates in writing within 5 working days." |

## Personal

The caller is employee `E-1001` in `data/mock_hr/employees.json`. The balance is a tool call, so it is not a source.

| Id | Kind | Sources | Quoted facts | E-1001 field and value | Arithmetic |
|---|---|---|---|---|---|
| HC-023 | personal | `leave/carryover.md` | `leave/carryover.md`: "The standard cap is 5 days."; "Employees with 10 or more completed years of service on 31 December have a cap of 8 days." | `leave_balances.vacation = 12.5` | 12.5 - 5 = 7.5 |
| HC-024 | personal | `leave/vacation.md` | `leave/vacation.md`: "The vacation balance may not go below zero. A request that would leave a negative balance is declined." | `leave_balances.vacation = 12.5` | 15 - 12.5 = 2.5 |
| HC-025 | personal | `leave/sick.md` | `leave/sick.md`: "An employee who has used all 8 sick days and has at least 90 days of service is covered by the short-term"; "The plan pays 60% of base salary for up to 12 weeks, on presentation of a medical certificate." | `leave_balances.sick = 5` | 5 - 0 = 5 days left before the balance is used up |
| HC-026 | personal | `leave/sick.md` | `leave/sick.md`: "Up to 2 of the 8 sick days per year may be used to care for a sick dependent child. These days come out of the" | `leave_balances.sick = 5` | 5 - 2 = 3 |
| HC-027 | personal | `leave/carryover.md` | `leave/carryover.md`: "The standard cap is 5 days."; "If it is approved, the cap is raised by up to 5 days and the"; "deadline for using the carried-over days moves from 31 March to 30 June." | `leave_balances.vacation = 12.5` | 5 + 5 = 10; 12.5 - 10 = 2.5 |
| HC-028 | personal | `leave/public-holidays.md` | `leave/public-holidays.md`: "A public holiday that falls inside a vacation period is not deducted from the vacation balance." | `leave_balances.vacation = 12.5` | 10 - 1 = 9; 12.5 - 9 = 3.5 |
| HC-029 | personal | `leave/vacation.md` | `leave/vacation.md`: "From the first day of the month after the third work anniversary, employees accrue 1.75 days per month," | `leave_balances.vacation = 12.5` | 12.5 + 4 x 1.75 = 19.5 |
| HC-030 | personal | `onboarding/offboarding.md`, `pay/payroll.md` | `onboarding/offboarding.md`: "The final salary and the payment for unused accrued vacation are made on the next regular pay date after the last"; "Unused sick days and floating days are not paid out."<br>`pay/payroll.md`: "Salaries are paid monthly, on the 25th of the month. When the 25th falls on a weekend or a public holiday, the salary"; "is paid on the last working day before it." | `leave_balances.vacation = 12.5`; `leave_balances.sick = 5` | 12.5 x 1 = 12.5 vacation days paid; 5 x 0 = 0 sick days paid |
| HC-031 | personal | `leave/bereavement.md` | `leave/bereavement.md`: "3 paid days for the death of a grandparent, a grandchild, or an in-law"; "If the funeral or the family gathering is more than 300 km from the employee's home, 2 additional paid days are" | `leave_balances.vacation = 12.5` | 3 + 2 = 5; 10 - 5 = 5; 12.5 - 5 = 7.5 |
| HC-032 | personal | `benefits/learning.md` | `benefits/learning.md`: "Employees may take up to 5 paid study days per calendar year to prepare for and sit a certification exam or to attend" | `leave_balances.vacation = 12.5` | 8 - 5 = 3; 12.5 - 3 = 9.5 |

## Bridging terms of the chained cases

Each term is in the first document and not in the question; it leads to the next document.

- HC-001: "Restricted" (`conduct/data-protection.md` to `workplace/remote-work.md`)
- HC-002: "probation" (`workplace/working-hours.md` to `onboarding/probation.md`)
- HC-003: "core hours" (`workplace/remote-work.md` to `workplace/working-hours.md`)
- HC-004: "final written warning" (`conduct/disciplinary.md` to `pay/bonus.md`)
- HC-005: "Disciplinary Procedure" (`workplace/performance-review.md` to `conduct/disciplinary.md`)
- HC-006: "Code of Conduct" (`conduct/conflict-of-interest.md` to `conduct/code-of-conduct.md`), then "Disciplinary Procedure" (`conduct/code-of-conduct.md` to `conduct/disciplinary.md`)
- HC-007: "Code of Conduct" (`pay/expenses.md` to `conduct/code-of-conduct.md`)
- HC-008: "payroll" (`pay/relocation.pdf` to `pay/payroll.md`)
- HC-009: "learning or relocation repayment" (`onboarding/offboarding.md` to `benefits/learning.md` and `pay/relocation.pdf`)
- HC-010: "unpaid leave" (`leave/bereavement.md` to `leave/unpaid.md`)
- HC-011: "retirement plan" (`onboarding/first-week.md` to `benefits/retirement.md`)
- HC-012: "expense tool" (`benefits/learning.md` to `pay/expenses.md`)

## Full-source coverage on the stub index

Measured on 2026-12-23 on the local stub index (33 documents, 165 chunks) after `uv run hrbot ingest data/corpus`. It is an
aid for writing the cases; SC-001 is measured on the Azure index (T022).

| Kind | Command | Covered | Share |
|---|---|---|---|
| chained | `uv run hrbot eval --coverage-only --mode rag --set eval/sets/v2.jsonl --subset chained` | 3 of 12 | 0.2500 |
| wide | `uv run hrbot eval --coverage-only --mode rag --set eval/sets/v2.jsonl --subset wide` | 1 of 10 | 0.1000 |
