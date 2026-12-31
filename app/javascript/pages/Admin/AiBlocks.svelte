<script lang="ts">
  import { Link } from "@inertiajs/svelte";
  import { adminAiBlocks } from "../../api";

  type Block = {
    id: number;
    user: string;
    project: string;
    repo_url: string | null;
    git: string | null;
    at: string;
    seconds: number;
    verdict: string;
    reason: string;
    flags: string[];
  };

  let {
    page_title,
    flagged_only,
    checks,
    blocks,
  }: {
    page_title: string;
    flagged_only: boolean;
    checks: { audited: number; disagreed: number };
    blocks: Block[];
  } = $props();
</script>

<svelte:head><title>{page_title}</title></svelte:head>

<h1 class="text-3xl font-bold text-surface-content mb-2">{page_title}</h1>
<p class="text-muted mb-4">
  Repository and git numbers are reported by the submitter's computer, so treat
  them as claims.
  <Link
    class="text-primary underline"
    href={adminAiBlocks.index.path(
      flagged_only ? {} : { query: { flagged: "true" } },
    )}
  >
    {flagged_only ? "Show all" : "Show flagged only"}
  </Link>
</p>

<p class="text-muted mb-4">
  Spot checks of the small model: {checks.audited} done, {checks.disagreed} where
  the big model disagreed.
</p>

<div class="overflow-x-auto">
  <table class="w-full text-sm text-left">
    <thead class="text-muted">
      <tr>
        <th>When</th><th>Builder</th><th>Project</th><th>Minutes</th>
        <th>Verdict</th><th>Reason</th><th>Flags</th>
      </tr>
    </thead>
    <tbody>
      {#each blocks as block (block.id)}
        <tr class="border-t border-surface-200">
          <td class="py-2 pr-3">{block.at}</td>
          <td class="pr-3">{block.user}</td>
          <td class="pr-3" title={block.git}>
            {block.project}
            {#if block.repo_url}<span class="text-muted">{block.repo_url}</span
              >{/if}
          </td>
          <td class="pr-3">{(block.seconds / 60).toFixed(1)}</td>
          <td class="pr-3">{block.verdict}</td>
          <td class="pr-3">{block.reason}</td>
          <td>{block.flags.join(", ")}</td>
        </tr>
      {/each}
    </tbody>
  </table>
</div>
