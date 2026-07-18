# Security Model

## Identity

Users authenticate with email/password and receive an HS256 JWT. Passwords are
hashed with Passlib bcrypt. `RAG_API_SECRET_KEY` must be unique per environment
and rotated if exposed.

The first administrator must present `RAG_BOOTSTRAP_ADMIN_TOKEN` during
registration. The API compares it in constant time and serializes the first-user
decision on PostgreSQL, preventing an unauthenticated race to claim admin access.
Rotate or unset the bootstrap token after initial provisioning.

## Roles

- `admin`: full document visibility, user administration, public publishing.
- `manager`: can publish public documents and access own/team/public documents.
- `employee`: can upload private/team documents and access own/team/public
  documents.

## Document Visibility

Authorization is enforced in the repository layer. The RAG flow intentionally
checks every Qdrant candidate against Postgres before it becomes prompt context.
Keyword search uses the same visibility query, so hybrid retrieval does not
bypass RBAC.

Visibility rules:

- `private`: owner or admin.
- `team`: same team or admin.
- `public`: any authenticated user.

## Operational Controls

- Do not expose Qdrant directly on the public internet.
- Keep `.env` out of git.
- Use TLS and a managed secret store in production.
- Keep the JWT signing key and bootstrap token separate.
- Add audit logs before handling regulated data.
- Add virus scanning and file-size limits before accepting untrusted uploads at
  scale.

## Hallucination Guard

The LLM prompt forbids outside knowledge and requires inline citations. The
backend also performs retrieval-grounding checks before and after generation. If
the retrieved chunks do not support the question, the response is the fixed
fallback: `I don't know based on provided documents.`
