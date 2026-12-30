UPDATE "user"
SET
  "password" = 'fake-hashed-password'::bytea,
  "dateOfBirth" = '01/01/2001',
  "validatedBirthDate" = CASE WHEN "validatedBirthDate" IS null THEN null ELSE '2001-01-01'::timestamp END,
  "phoneNumber" = fake_phone_number_from_id(id)
WHERE email LIKE '%@passculture.app';