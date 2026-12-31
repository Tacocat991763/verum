<script lang="ts">
  import Button from "../../components/Button.svelte";
  import ScreenHeader from "./components/ScreenHeader.svelte";

  interface Props {
    onDone: () => void;
  }

  let { onDone }: Props = $props();

  const steps = [
    "Open the Extensions menu",
    'Search for "WakaTime"',
    'Install "WakaTime"',
  ];
</script>

<div class="space-y-8 sm:space-y-10">
  <ScreenHeader
    emoji="/images/emojis/ms-computer.svg"
    title="Awesome!"
    subtitle="Now let's install the WakaTime extension. It is what sends your time to Verum."
  />

  <div class="grid grid-cols-1 gap-6 md:grid-cols-3">
    {#each steps as step, i (step)}
      <div class="text-center">
        <div
          class="mx-auto flex size-9 items-center justify-center rounded-full border border-surface-300 bg-surface-100 font-semibold"
        >
          {i + 1}
        </div>
        <h2 class="mt-3 font-semibold text-balance">{step}</h2>
      </div>
    {/each}
  </div>

  <div class="text-center">
    <p class="text-base font-semibold text-balance sm:text-lg">
      If it asks for an API key, don't worry. The next step sets it.
    </p>
    <div class="mt-6">
      <Button variant="dark" size="lg" onclick={onDone}>Next</Button>
    </div>
  </div>
</div>
