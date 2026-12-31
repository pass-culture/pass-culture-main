UPDATE
  collective_offer_template
SET
  "bookingEmails" = ARRAY['template-' || id || '-booking-email@anonymized.email'],
  "contactEmail" = 'template-' || id || '-contact-email@anonymized.email',
  "contactPhone" = fake_phone_number_from_id(id);