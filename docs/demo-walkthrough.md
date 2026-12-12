# Daily Brew reviewer walkthrough

1. Follow the [README](../README.md) and import the committed synthetic support dataset.
2. Open the storefront. Navigate to the brew guide and FAQ, then open Brew Buddy. With a configured Groq key, ask how to serve Original cold brew. Confirm the reply is grounded in the knowledge base. Ask how to handle a damaged delivery and verify the response requests the order number and damage description and offers support review.
3. Open `/staff` and sign in with the local staff credential. Look up a synthetic order by phone, order ID or AWB. Page through open tickets and inspect delayed-shipment and multiple-ticket alerts. Save an edited draft and verify it remains marked unsent after refresh.
4. For the engineering review, compare the [live chatbot reports](prompt9-serving-completeness.md) and the [100,000-order search benchmark](part-c-order-tracking.md#100000-order-sqlite-benchmark). Inspect [backup recovery](database-backup-recovery.md), the [release assessment](final-release-assessment.md), and the [license review](third-party-license-review.md).

Use synthetic data for any demonstration. A reviewer can run the offline tests independently of Groq. Production deployment and container distribution have separate approval gates.
