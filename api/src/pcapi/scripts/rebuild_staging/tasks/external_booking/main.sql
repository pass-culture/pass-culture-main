UPDATE
  external_booking
SET
  barcode=ROUND(RANDOM() * 9999999999999)::VARCHAR(13);