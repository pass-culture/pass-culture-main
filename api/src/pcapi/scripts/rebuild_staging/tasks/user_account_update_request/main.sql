-- anonymize user_account_update_request
UPDATE
  "user_account_update_request"
SET
  "firstName" = fake_first_name("id")
WHERE
  "firstName" IS NOT NULL;

UPDATE
  "user_account_update_request"
SET
  "newFirstName" = fake_first_name("dsApplicationId")
WHERE
  "newFirstName" IS NOT NULL;

UPDATE
  "user_account_update_request"
SET
  "lastName" = fake_last_name("id")
WHERE
  "lastName" IS NOT NULL;

UPDATE
  "user_account_update_request"
SET
  "newLastName" = fake_last_name("dsApplicationId")
WHERE
  "newLastName" IS NOT NULL;

UPDATE
  "user_account_update_request"
SET
  "email" = 'user_account_update_request' || "id" || '@anonymized.email';

UPDATE
  "user_account_update_request"
SET
  "newEmail" = 'new_email_user_account_update_request' || "id" || '@anonymized.email'
WHERE
  "newEmail" IS NOT NULL;

UPDATE
  "user_account_update_request"
SET
  "oldEmail" = 'old_email_user_account_update_request' || "id" || '@anonymized.email'
WHERE
  "oldEmail" IS NOT NULL;

UPDATE
  "user_account_update_request"
SET
  "newPhoneNumber" = fake_phone_number_from_id("id")
WHERE
  "newPhoneNumber" IS NOT NULL;

UPDATE
  "user_account_update_request"
SET
  "dsTechnicalId" = fake_ds_technical_id_from_id("id")
WHERE
  "dsTechnicalId" IS NOT NULL;