require "application_system_test_case"

class SetupTest < ApplicationSystemTestCase
  setup do
    @user = create(:user, :with_email)
    sign_in_as(@user)
  end

  test "old wakatime_setup routes redirect to /setup" do
    visit "/my/wakatime_setup"
    assert_current_path "/setup"
    assert_text "Welcome to Verum!"
  end

  test "terminal flow shows the setup command with per-OS tabs" do
    visit setup_path

    assert_text "Welcome to Verum!"
    click_on "Yes, I have an editor installed"

    assert_text "Are you comfortable pasting a command in your terminal, or would you like to set up by hand?"
    click_on "One command, then install the WakaTime plugin"

    # Non-Windows user agents default to a Unix shell command.
    assert_text "sync_ai_disabled"

    click_on "Windows"
    assert_text "Set-Content"
    assert_text "type \"PowerShell\""

    click_on "macOS"
    assert_text "sync_ai_disabled"
    assert_text "Spotlight"

    click_on "Linux"
    assert_text "sync_ai_disabled"
    assert_text "Ctrl + Alt + T"

    click_on "WSL"
    assert_text "sync_ai_disabled"
    assert_text "type wsl"

    click_on "I'm done!"
    assert_text "Fair Play Policy"
  end

  test "codespaces flow walks through the extension install" do
    visit setup_path

    click_on "No, I don't have an editor installed"
    assert_text "Are you able to install programs on your computer?"

    click_on "No, I can't download programs"
    assert_text "github.com/codespaces"

    click_on "Continue"
    assert_text "Install \"WakaTime\""

    click_on "Next"
    assert_text "sync_ai_disabled"

    click_on "I'm done!"
    assert_text "Fair Play Policy"
  end
end
