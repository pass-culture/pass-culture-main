UPDATE
  venue_contact
SET
  "email" = 'venue-' || id || '-contact-email@anonymized.email',
  phone_number = fake_phone_number_from_id(id);