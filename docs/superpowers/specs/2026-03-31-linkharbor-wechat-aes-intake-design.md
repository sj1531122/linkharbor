# LinkHarbor WeChat AES Intake Design

Date: 2026-03-31

## Summary

Add inbound support for WeChat encrypted callbacks so LinkHarbor can receive messages when the public account callback is configured for compatibility mode or safe mode.

This change is intentionally narrow. It only covers inbound verification and decryption for callback validation and message delivery. It does not add encrypted passive replies.

## Goals

- Accept encrypted `GET /wechat/callback` verification requests
- Accept encrypted `POST /wechat/callback` deliveries
- Keep the existing plaintext intake behavior unchanged
- Reuse the existing intake pipeline after decryption

## Non-Goals

- No encrypted passive reply support
- No outbound customer-service messaging
- No broader WeChat platform abstraction

## Design

### Crypto Boundary

Add a small WeChat crypto module responsible for:

- AES-CBC decryption using `EncodingAESKey`
- SHA1 verification for `msg_signature`
- Decrypting encrypted `echostr`
- Decrypting the `<Encrypt>` payload from callback XML

The crypto module should return plaintext XML or plaintext `echostr` and keep route-level code thin.

### Route Behavior

- Plaintext mode continues to verify with `signature`
- AES mode switches to `msg_signature`
- `GET /wechat/callback` returns decrypted plaintext when `encrypt_type=aes`
- `POST /wechat/callback` decrypts first, then parses and ingests exactly like plaintext mode
- Missing AES config for an AES request should fail fast with `400`

### Configuration

Add:

- `LINKHARBOR_WECHAT_APP_ID`
- `LINKHARBOR_WECHAT_ENCODING_AES_KEY`

If unset, plaintext mode still works. AES requests should be rejected rather than partially processed.

### Testing

Add tests for:

- encrypted callback verification on `GET`
- encrypted message delivery on `POST`
- missing/invalid AES signature rejection

