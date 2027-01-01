github-actions-hook
===================

GitHub Action code that runs via pull_request_target and updates labels.

See docs at https://docs.github.com/en/actions/tutorials/create-actions/create-a-composite-action

This tries to use stdlib only for runtime.
During development, we might have other tools like black or ruff.


Production
----------

See .github/workflows/test.yaml for how to deploy it for a separate repo.

Note that the actions will run "in the background" and you will not see any status as part of the PR.
You can view the runs as part of the "Actions" page of each repo.
Ex https://github.com/twisted/github-actions-hook/actions

It can take about 1 minute for the action to be executed.

To allow setting the twisted-contributors teams we need a API token that has read access to the organization teams,
besides the PR read/write permissions.

A GitHub App was created at https://github.com/organizations/twisted/settings/apps/gh-hooks-actions with a private key.
The App has no webhook enabled and is available only for Twisted org.

Make sure the app is installed for the targeted repos at https://github.com/organizations/twisted/settings/apps/gh-hooks-actions/installations

Make sure the app private key credentials are available as a secret in the target repository.
Ex at https://github.com/twisted/github-actions-hook/settings/secrets/actions


Development
-----------

To work on this you will need the GitHub API fine-grained token for repo
"twisted/github-actions-hook" with the following permissions:

* issues: read, write - to manage labels
* pull_requests: read, write - to request a review

Then use the existing sample files to trigger some requests::

    $ GITHUB_EVENT_PATH=test-events/created-pr-comment.json GITHUB_TOKEN=42  python entrypoint.py

File is formatted with `ruff format entrypoint.py`
