const BUDGET_FREEZE_NOTICE_START = Date.parse('2027-01-01T23:00:00Z')

export const isBudgetFreezeNoticeActive = () =>
  Date.now() >= BUDGET_FREEZE_NOTICE_START
