UPDATE "offerer_invitation"
SET
  "email" = 'user' || "id" || '@anonymized.email'
WHERE 
  email NOT LIKE '%@passculture.app';