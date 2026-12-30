-- anonymize special events response
UPDATE
  "special_event_response"
SET
  "email" = 'special_event' || "id" || '@anonymized.email',
  "phoneNumber" = fake_phone_number_from_id("userId");