# Coordinated payroll boundary

The booking/cancellation service takes an Employee row lock and uses current
locking reads for salary-slip coverage, existing Additional Salary references,
attendance-penalty and absence checks. HRIS's paired Salary Slip guard uses the
same Employee lock. Company is revalidated after the lock. Upgrade HRIS before
this Discipline version when both are installed: the new optional for_update
argument is required on its period guard. Standalone Discipline remains supported.
No automatic cancellation/offset of an attendance penalty. Real transaction
concurrency and native HRMS writers, independent same-day offences, Half Day,
unmarked attendance, cap policy and live payroll still need validation.
