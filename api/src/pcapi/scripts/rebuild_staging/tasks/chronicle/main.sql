-- Anonymize redactor for table chronicle
UPDATE 
  "chronicle"
SET
  "email" = 'chronicle' || "id" || '@anonymized.email',
  "firstName" = fake_first_name("id");