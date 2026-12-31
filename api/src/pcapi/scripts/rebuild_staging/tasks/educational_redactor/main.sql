UPDATE educational_redactor
SET
  email = 'redactor-' || id || '@anonymized.email',
  "firstName" = fake_first_name(id),
  "lastName" = fake_last_name(id)
;