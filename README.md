# Behind The Dark Sea — Autonomous Content Factory

An entertainment-first short-video content pipeline for Arabic social channels.

## What it creates
- Short vertical video concepts designed around retention and meaningful interaction.
- Riddles, observation challenges, quizzes, difficult choices, fictional investigations, twist stories, and cautious unusual facts.
- Arabic voiceover script, 5–7 scene plans, English Leonardo image prompts, on-screen text, sound effects/music direction, caption, pinned comment, follow CTA, hashtags, and answer/reveal.
- Recent-topic avoidance using the latest 20 content files.

## Quality rules
- The opening must hook viewers immediately; the script must build curiosity and end with one clear interaction prompt.
- Puzzles require a fair, explained solution.
- Fictional stories/investigations must be labeled as fiction.
- Uncertain factual claims must be softened or replaced; fabricated sources and presenting fiction as fact are prohibited.
- The pipeline checks completeness and production readiness. It does not claim academic fact verification.

## Run
1. Add the repository secret `GEMINI_API_KEY`.
2. Open Actions → Daily Content Generator → Run workflow.
3. The workflow runs tests, generates content, checks its production package, and saves approved files under `content/`.
4. The schedule runs daily at 07:00 UTC.

## Important limitations
This repository generates scripts and production prompts. It does not render actual images, synthesize voice, edit videos, or publish to Facebook/YouTube/TikTok. Those require separate services and explicit integrations.
