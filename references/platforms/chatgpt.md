# ChatGPT adapter

Identify the actual ChatGPT surface and its available configuration. Do not infer
skill loading, terminal access, background execution, or integration access from
the model name. A Markdown attachment alone is not proof of skill installation.

## Portable setup

Where native Skills are available, use **Skills → Add → Upload from your computer**
and verify installation in that workspace. Use the skill picker for a direct test,
then try a fresh chat with an ordinary request to evaluate automatic selection.
Check which version and files are available on each surface separately.

For a conversation without native skill support:

1. Provide the body of the core `SKILL.md` as task instructions, or place it in an
   editable instructions field where the host supports that workflow.
2. Make relevant Blueprints and this adapter accessible as files or supplied text.
   If relative paths cannot be resolved, use their filenames and provide the content.
3. Explicitly request DBS for the reusable capability. Do not rely solely on YAML
   frontmatter for automatic activation in a normal conversation.

Confirm Skills eligibility and the actual import control in the target workspace.
If unavailable, supply the entrypoint and required references as context and
record that as explicit use. Do not infer availability from a plan label.
Combine the [shared template](../../templates/generic-skill-template.md)
with the [ChatGPT extension](../../templates/chatgpt-skill-template.md).

## Capability mapping

Map Solutions only to enabled capabilities: native tools, apps/connectors,
plugins, actions, MCP-backed integrations, code execution, browser/computer use,
or file generation where exposed. Configure required integrations separately.
If no execution capability is available, provide a concrete draft and explain
which execution step remains unperformed. Do not pretend scripts have run.

Knowledge retrieval is host-managed; explicitly surface essential constraints in
instructions and test that necessary references are used. Review generated file
content, provide an actual downloadable artifact when possible, and distinguish
file creation from public publication. A reminder request goes to an available
scheduler only when requested and authorized. Confirm its result before claiming success.

## Acceptance smoke test

Ask for a reusable house-style report workflow with a supplied style reference.
Check that the reference influences the draft. Disable an optional execution tool
and check that the output accurately identifies the limitation. Record the surface
and configuration rather than claiming coverage of every ChatGPT environment.

Official references (reviewed 2026-12-29):
- [Skills in ChatGPT](https://help.openai.com/articles/20001066-skills-in-chatgpt)
- [Legacy GPT retirement and exceptions](https://help.openai.com/en/articles/8554397-creating-a-gpt)
- [Build skills](https://learn.chatgpt.com/docs/build-skills)
