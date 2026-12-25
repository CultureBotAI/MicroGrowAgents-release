# Content Guidelines for README and Repository Documentation

This document specifies content that should **NOT** be included in the README.md or other public-facing repository materials.

## ❌ Content to Exclude

### 1. Conference Presentations and Symposia

**Do not include:**
- Conference presentation titles or abstracts
- Symposium participation details
- Talk descriptions or promotional materials
- Example: "2026 NorCal Geobiology Symposium" content

**Rationale:** Conferences are time-sensitive promotional content that becomes outdated and clutters technical documentation.

### 2. Platform/Initiative Branding Sections

**Do not include:**
- Detailed "Platform Components" sections describing multi-project ecosystems
- Promotional descriptions of related projects (KG-Microbe, KOGUT, etc.)
- "Use Cases" marketing lists
- Initiative-level branding content

**Rationale:** The README should focus on **this repository's** technical capabilities, not broader organizational initiatives.

**Exception:** Brief mentions in the project overview are acceptable (e.g., "Part of the CultureBotAI initiative").

### 3. Release Announcements

**Do not include:**
- "Latest Release" promotional sections
- Feature highlight bullets for recent versions
- Release dates and version-specific promotional content
- Example: "Latest Release: MP_plus v10 (February 2026)" sections

**Rationale:** Release notes belong in CHANGELOG.md or GitHub Releases, not the README. Promotional release content becomes stale quickly.

### 4. Detailed Citation Sections with Publications Lists

**Do not include:**
- Full BibTeX citations with author lists
- "Related Publications" lists
- Publication-specific details (symposia, proceedings, etc.)

**Keep simple:**
```markdown
## Citation

If you use MicroGrowAgents in your research, please cite the preprint named in
[`CITATION.cff`](CITATION.cff).
```

**Rationale:** Publication lists require constant maintenance and are better handled by academic profiles (ORCID, Google Scholar) or a separate PUBLICATIONS.md file.

### 5. Detailed Metrics and Statistics

**Do not include:**
- Specific node/edge counts from knowledge graphs
- Citation coverage percentages
- Detailed genome annotation statistics in promotional context

**Exception:** Technical examples and API documentation can include specific numbers when demonstrating functionality.

**Rationale:** Metrics change frequently and create maintenance burden. They're appropriate for papers/presentations, not repository README files.

---

## ✅ Content to Include

### Focus Areas for README.md

1. **Installation Instructions** - Clear, tested installation steps
2. **Quick Start Examples** - Working code snippets users can run immediately
3. **Core Capabilities** - Technical features with usage examples
4. **API Documentation** - Function signatures, parameters, return values
5. **Repository Structure** - File organization and module descriptions
6. **Development Workflow** - Testing, building, contributing
7. **Technical Architecture** - System design, data flow, dependencies
8. **Contact Information** - Maintainer/PI information (minimal)

### Appropriate Detail Level

- **Good:** "Multi-agent system for microbial growth media design"
- **Too promotional:** "Bridges the microbial cultivation gap through AI-powered..."
- **Good:** "Integrates KG-Microbe knowledge graph"
- **Too detailed:** "KG-Microbe: 1.5M nodes, 5.1M edges, 864,363 validated species..."

---

## Rationale Summary

The README should be:
- **Technical, not promotional**
- **Stable, not time-sensitive**
- **Focused on this repository, not related projects**
- **Maintainable with minimal updates**
- **Useful for developers, not marketing audiences**

---

## When to Update These Guidelines

These guidelines should be reviewed when:
1. Adding new sections to README.md
2. Updating project documentation structure
3. Preparing materials for external audiences (conferences, publications)
4. Onboarding new contributors who may add promotional content

---

**Last Updated:** 2026-02-05
**Removed Content Reference:** See commit 1411c3c (February 2026) for examples of content that was removed per these guidelines.
