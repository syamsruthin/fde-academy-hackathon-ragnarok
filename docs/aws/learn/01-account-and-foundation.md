# Lesson 1: account, cost and infrastructure as code

**After this lesson you can** explain how a team sets up a cloud account safely, who is allowed to deploy, and why nobody clicks things together by hand.

Everything here is in one file: [infra/foundation.yaml](../../../infra/foundation.yaml).

## 1. Why: three things come before the application

| Need | Without it | What we built |
|---|---|---|
| Know when money is spent | A loop or an attack shows up on the bill | Two budgets and an alert topic |
| Be able to rebuild everything | Nobody remembers what was clicked, and staging drifts from production | A CloudFormation template |
| Limit who can change things | One leaked key gives away the account | Short-lived roles with small permissions |

## 2. Build

### Infrastructure as code

CloudFormation reads the file, works out the order and creates the resources as one **stack**. If one fails, it undoes the rest. Updating means changing the file, and CloudFormation applies only the difference.

*Alternatives:* **Terraform** works across clouds and keeps its own state file that you must store and lock. **CDK** lets you write Python or TypeScript that turns into CloudFormation. We use plain CloudFormation because everything is on AWS, there is no state file to look after, and you can see exactly what is created.

### Budgets and alerts

A budget does not stop spending. It tells you. We have two:

- **Monthly, $5:** an email at half, and when the forecast passes the limit.
- **Credits, $100:** emails at 20%, 50% and 80%.

Look for `IncludeCredit: false`. With credits included, the cost would show as zero until the credits ran out, and the alarm would stay silent. We want to see what the usage *would* cost.

The budget sends to a **topic** (SNS), not to an email address. Whoever needs to know subscribes to the topic. Alarms can later use the same topic, and a chat channel could be added without touching them.

### Deploying without a stored key

The old way is to create an AWS key and paste it into GitHub. It lives for years and leaks easily. We use **OIDC**:

1. A GitHub job starts and receives a signed token that says which repository and branch it runs for.
2. It shows the token to AWS.
3. AWS checks the signature, and checks that the repository and branch match our rule.
4. AWS returns credentials that expire within an hour.

The rule is the `token.actions.githubusercontent.com:sub` condition. Without it, **any** repository on GitHub could take the role.

**This failed on our first release, and it is a good story to tell.** The rule said `repo:owner/name:...`, as most guides do. GitHub now sends `repo:owner@id/name@id:...` for this repository, so AWS refused the job with "Not authorized to perform sts:AssumeRoleWithWebIdentity". The GitHub log did not say why. **CloudTrail**, AWS's record of every API call, showed the exact text GitHub had sent. The ids are safer: if someone deletes an account and another person takes its name, the id does not match.

### Three layers of permission

| Layer | Who | Can do |
|---|---|---|
| `claims-assistant-github-deploy` | The GitHub job | Upload a release and ask CloudFormation to apply it |
| `claims-assistant-stack` | CloudFormation | Create our kinds of resources, limited to names starting `claims-assistant-` where AWS allows that |
| `claims-assistant-app-boundary` | A ceiling on every role the app gets | Read and write our tables, read our secrets, write logs, call Nova |

The **permissions boundary** is the interesting one. Someone who can create roles can normally create a powerful one and use it. Here, CloudFormation may create a role *only if* the boundary is attached, so nothing it creates can go past that ceiling.

### The secret

The OpenRouter key goes into Parameter Store as a `SecureString`, which is encrypted. The function reads it when it starts. CloudFormation cannot create a `SecureString`, and that is helpful: the value never passes through a template.

*Alternative:* **Secrets Manager** can rotate secrets automatically, and charges per secret each month. We have one key that we change by hand, so the free option is enough.

## 3. See it

In the AWS console, with the region set to **Mumbai**:

1. **CloudFormation → Stacks → claims-assistant-foundation.** Open *Events* to see the order, and *Resources* for the list.
2. **Billing → Budgets.** Both budgets, with their thresholds.
3. **IAM → Roles → claims-assistant-github-deploy → Trust relationships.** Find the line that names the repository and the branch.
4. **SNS → Topics → claims-assistant-alerts → Access policy.** Find which services may publish.

## 4. Break it

Test a permission without touching anything:

1. Open **IAM → Policy simulator** and choose the role `claims-assistant-github-deploy`.
2. Test the action `DeleteTable` of DynamoDB. It should be denied.
3. Test `PassRole` of IAM with the resource left as `*`. Denied again: the job may hand over one named role only.

Ask yourself what an attacker with this role *could* still do. They could deploy a bad release to staging. That is why production needs a person to approve it.

## 5. Explain it back

1. A colleague says "we have a budget, so we can't overspend". What is wrong with that, and what would stop the spending?
2. How does GitHub deploy to your account when no AWS key is stored anywhere? Walk through the steps.
3. What is a permissions boundary, and which attack does it stop here?

<details>
<summary>Hints</summary>

1. Budgets notify, and the cost data arrives hours late. In this design the real limits are the daily question limit and the API rate limit. A monthly cap on the model key would be a third, but the key we use belongs to someone else.
2. Signed token, trust rule on repository and branch, credentials that expire. Say what happens if the `sub` check is missing.
3. Privilege escalation through role creation. A boundary never grants anything. The role gets only what its policy *and* the boundary both allow.

</details>
