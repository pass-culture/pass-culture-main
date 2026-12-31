UPDATE educational_institution
SET
  email = 'institution-' || id || '@anonymized.email',
  "phoneNumber" = fake_phone_number_from_id(id)
;