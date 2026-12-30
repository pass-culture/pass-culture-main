UPDATE "user_email_history"
SET
    "oldUserEmail" = 'old_user' || "id",
    "oldDomainEmail" =  'anonymized.email',
    "newUserEmail" = 'user' || "id",
    "newDomainEmail" = 'anonymized.email'
;