-- anonymize special event answers
UPDATE
  special_event_answer
SET
  "text" = 'special_event_answer ' || "id";