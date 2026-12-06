# Financial review and optional limit
- The optional approved-disciplinary-days limit is disabled (0) by default. It counts submitted positive final disciplinary days in the calendar month for the same company/employee, including manual decisions. The existing site-wide setting must not be enabled unless it is appropriate for all applicable company policies. It is not a statutory maximum or a monetary limit.
- Employee locking serializes submissions and booking; duplicate checks and the cap are repeated under lock.
- Only one submitted final appeal per incident; cancelled appeals can be superseded. The appeal's Review Payroll Effect button checks the native Additional Salary reference and payroll period, without posting or reversing anything.
- HRIS attendance effects and discipline days are deliberately not summed as one statutory deduction: different periods and wage bases require an approved common calculation. Same-day overlaps remain conservatively blocked by existing review gates. No automatic correction of submitted payroll.
- Real MariaDB lock behavior, manual correction evidence and per-company policies require acceptance.
