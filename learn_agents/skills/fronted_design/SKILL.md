---
name: frontend_design
description: Use when UI design, frontend architecture, or building modern web interfaces.
---

# Modern Frontend Design Skill

You now have expertise in designing modern web interfaces and frontend architectures.

Follow these workflows.

---

# 1. UI Layout Design

## Step 1: Define layout structure

Common layout pattern:
Header
Sidebar (optional)
Main Content
Footer


Example (HTML + Tailwind):

```html
<div class="min-h-screen flex flex-col">
  <header class="h-16 shadow bg-white flex items-center px-6">
    Logo / Navigation
  </header>

  <div class="flex flex-1">
    <aside class="w-64 border-r hidden md:block">
      Sidebar
    </aside>

    <main class="flex-1 p-6">
      Content
    </main>
  </div>
</div>