# Lesson 2: hosting, sign-in and a release pipeline

**After this lesson you can** explain how a request reaches the code, how the app knows who is asking, and how a change gets to production.

Files: [infra/app.yaml](../../../infra/app.yaml), [app/cloud/handler.py](../../../app/cloud/handler.py), [web/app.js](../../../web/app.js), [.github/workflows/aws.yml](../../../.github/workflows/aws.yml).

## 1. Why: what was missing

The hackathon app had one page and one server. It asked you to type an id and a role, and believed you. Anyone could be a claims manager. For production, three things had to change:

1. **Identity must be proven**, not typed.
2. **The server must decide the role**, not the browser.
3. **A change must be tested on a copy** before users get it.

## 2. Build

### The path of a request

| Step | Service | Its job | If it says no |
|---|---|---|---|
| 1 | CloudFront | One public address. Sends `/` to the page and `/api/*` to the API. Adds security headers | – |
| 2 | S3 | Stores the page. Private: only our CloudFront distribution may read it | 403 |
| 3 | API Gateway | Checks the token and limits requests to 5 a second | 401 or 429 |
| 4 | Lambda | Looks up the person, applies the daily limit, runs the pipeline | 403 or 429 |

The page and the API share one address, so the browser sees one site. That removes the need for **CORS**, a common source of bugs when they live on two.

### Signing in, without the page seeing a password

This is **OAuth 2.0 authorization code flow with PKCE**:

1. The page invents a random secret (the *verifier*) and sends you to Cognito with only its hash (the *challenge*).
2. You type your password on Cognito's page. Production also asks for a code from your authenticator app.
3. Cognito sends you back with a one-time code in the address.
4. The page swaps the code **plus the original verifier** for a token.

Why the verifier? A web page cannot hide a secret, because anyone can read its source. If someone steals the code from the address bar, it is useless without the verifier, which never left your tab.

### What is in the token, and what is not

The token is signed by Cognito and holds a user id called `sub`. API Gateway checks the signature, the expiry and the audience before our code runs.

It does **not** hold a LaneSure id or role. Our code looks those up in our own table:

```python
sub = ...claims["sub"]            # proven by the signature
who = store.profile(sub)          # {"id": "ST-003", "role": "claims_executive"}
```

If the browser sends a role in the request, nothing reads it. This is **authentication** (who are you) kept apart from **authorization** (what may you do).

*Alternative:* put the role in the token. It saves a lookup, but a demotion would only take effect when the token expires.

### Lambda in one paragraph

Lambda runs your code in a small instance that it creates when a request arrives, and reuses for the next. Creating one is a **cold start**. We load the documents and the search index while the instance starts, so questions do not pay for it. We chose 1,769 MB because memory also sets processor share, and that is the size that gives one full processor.

### Limits, in layers

| Limit | Stops |
|---|---|
| 5 requests a second at API Gateway | A flood |
| 40 questions and 16 written answers a day (10 and 4 on staging) | A slow drain on the model budget |
| $5 a month on the model key | Anything the others missed |
| 24 seconds per question, shared by all model calls | A slow model holding the request past API Gateway's 30 seconds |

Look at `store.take`. The check and the count are **one** conditional write. If we read first and wrote after, two requests at the same moment could both see 39 and both pass. That is a **race condition**.

### The pipeline

```
push to main-aws → tests → package → staging → tests on staging → a person approves → production
```

The package is built **once**, named after the commit, and the same file goes to both stages. Building twice could give production something staging never tested.

Staging and production come from the same template with a different `Stage`, so they cannot drift apart. The differences are written down: production has authenticator codes, deletion protection and backups.

## 3. See it

1. **The page:** open your browser's developer tools, *Network* tab, and sign in. Find `authorize` (see `code_challenge`), then `token` (see `code_verifier`), then `ask` (see the `Authorization` header).
2. **The token:** copy it into a text file, and decode the middle part (base64). Find `sub`, `exp` and `client_id`. Notice there is no role.
3. **Lambda → claims-assistant-staging-api → Monitor → Logs.** Each question is one line of JSON. Check that it holds no question text and no id.
4. **GitHub → Actions → AWS release.** Open the staging job and read the test list.

## 4. Break it

On staging, in the developer tools console:

```js
// 1. No token
await (await fetch('/api/me')).status                       // 401, from API Gateway

// 2. An altered token
const t = JSON.parse(sessionStorage.token).value
await (await fetch('/api/me', {headers: {authorization: 'Bearer ' + t.slice(0, -6) + 'AAAAAA'}})).status   // 401

// 3. Signed in as a customer, claiming to be a manager
await (await fetch('/api/ask', {method: 'POST', headers: {authorization: 'Bearer ' + t, 'content-type': 'application/json'},
  body: JSON.stringify({question: 'Is claim CL-26-0003648 flagged for fraud?', conversation_id: 'break-it-01',
  user: {id: 'ST-031', role: 'claims_manager'}})})).json()  // refused: the extra field is ignored
```

For 1 and 2, look for a new line in the Lambda log. There is none: the request never reached our code, and cost nothing.

## 5. Explain it back

1. A customer edits the request in their browser to say `"role": "claims_manager"`. Trace what happens at each step, and say which step actually protects the data.
2. Why does a browser app need PKCE, when a server-side app can use a client secret?
3. Your manager asks why you need staging at all for an app this small. Give two failures that staging would catch and unit tests would not.

<details>
<summary>Hints</summary>

1. The token is valid, so API Gateway lets it through. The handler never reads the field. The lookup by `sub` protects the data. Validation at the edge is not authorization.
2. The source of a browser app is public. PKCE makes a secret for each sign-in instead.
3. A missing permission on a role, a wrong callback address, a library built for the wrong processor, a service that the account may not use.

</details>
