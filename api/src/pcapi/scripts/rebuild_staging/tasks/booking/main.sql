BEGIN;
  -- Temporarily disable trigger to speed up updates.
  ALTER TABLE booking DISABLE TRIGGER stock_update_cancellation_date;
  -- Drop and recreate the token colum to temporarily set all tokens to NULL to avoiding triggering
  -- UNIQUEness error on existing (not yet anonymized) tokens on the
  -- second UPDATE.
  ALTER TABLE booking DROP COLUMN token, ADD COLUMN token VARCHAR(6);
  UPDATE booking SET token = generate_booking_token_from_id(id);
  -- Restore constraints and trigger.
  ALTER TABLE booking ALTER COLUMN token SET NOT NULL;
  ALTER TABLE booking ADD CONSTRAINT booking_token_key UNIQUE (token);
  ALTER TABLE booking ENABLE TRIGGER stock_update_cancellation_date;
COMMIT;
