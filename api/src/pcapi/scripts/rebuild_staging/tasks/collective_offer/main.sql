UPDATE
  collective_offer
SET
  "bookingEmails" = ARRAY['offer-' || id || '-booking-email@anonymized.email'],
  "contactEmail" = 'offer-' || id || '-contact-email@anonymized.email',
  "contactPhone" = fake_phone_number_from_id(id);