UPDATE 
  venue
SET
  "dmsToken" = 'dms-token-' || id,
  "bookingEmail" = 'venue-' || id || '-booking-email@anonymized.email',
  "collectiveEmail" = 'venue-' || id || '-collective-email@anonymized.email',
  "collectivePhone" = fake_phone_number_from_id(id);