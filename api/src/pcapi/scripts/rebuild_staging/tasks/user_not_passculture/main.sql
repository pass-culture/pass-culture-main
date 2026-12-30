UPDATE
  "user"
SET
  "email" = 'user' || "id" || '@anonymized.email',
  "password" = 'fake-hashed-password'::bytea,
  "firstName" = fake_first_name(id),
  "lastName" = fake_last_name(id),
  "dateOfBirth" = '01/01/2001',
  "validatedBirthDate" = case when "validatedBirthDate" is null then null else '2001-01-01'::timestamp end,
  "idPieceNumber" = case when "idPieceNumber" is null then null else fake_id_piece_number_from_id(id) end,
  "phoneNumber" = fake_phone_number_from_id(id)
WHERE
  email NOT LIKE '%@passculture.app';