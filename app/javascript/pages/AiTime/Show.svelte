<script lang="ts">
  type Period = {
    label: string;
    ai_seconds: number;
    hand_seconds: number;
    total_seconds: number;
  };
  type Block = {
    id: number;
    project: string;
    seconds: number;
    at: string;
    verdict: string;
    reason: string;
    flags: string[];
  };

  let {
    page_title,
    periods,
    blocks,
  }: { page_title: string; periods: Period[]; blocks: Block[] } = $props();

  const hours = (seconds: number) => {
    const minutes = Math.floor(seconds / 60);
    return `${Math.floor(minutes / 60)}h ${minutes % 60}m`;
  };
</script>

<svelte:head><title>{page_title}</title></svelte:head>

<h1 class="text-4xl font-extrabold tracking-tight text-surface-content mb-2">
  AI time
</h1>
<p class="text-muted mb-6">
  Time with AI tools beside code you wrote yourself. Overlapping moments count
  once in the total.
</p>

<div class="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
  {#each periods as period (period.label)}
    <div
      class="bg-surface/75 border border-white rounded-3xl p-7 shadow-xl shadow-blue/10"
    >
      <h2 class="text-muted text-sm">{period.label}</h2>
      <p class="text-2xl font-bold text-surface-content">
        {hours(period.total_seconds)}
      </p>
      <p class="text-sm text-muted">
        AI {hours(period.ai_seconds)}, hand-written {hours(period.hand_seconds)}
      </p>
    </div>
  {/each}
</div>

{#if blocks.length === 0}
  <p class="text-muted">
    Nothing submitted from the recorder yet.
    <a class="underline" href="/docs/ai-time">How to track AI time</a>.
  </p>
{:else}
  <div class="overflow-x-auto">
    <table class="w-full text-sm text-left">
      <thead class="text-muted">
        <tr><th>When</th><th>Project</th><th>Minutes</th><th>Why</th></tr>
      </thead>
      <tbody>
        {#each blocks as block (block.id)}
          <tr class="border-t border-surface-200">
            <td class="py-2 pr-3">{block.at}</td>
            <td class="pr-3">{block.project}</td>
            <td class="pr-3">{(block.seconds / 60).toFixed(1)}</td>
            <td>
              {block.reason}
              {#if block.flags.length}
                <strong>({block.flags.join(", ")})</strong>
              {/if}
            </td>
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
{/if}
