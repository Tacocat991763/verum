require "test_helper"

class RecorderTimeTest < ActiveSupport::TestCase
  setup do
    @user = User.create!(timezone: "UTC")
    @start = 1.hour.ago.to_i
  end

  def span(from, to, project: "game")
    RecorderSpan.create!(user: @user, project: project, started_at: @start + from, ended_at: @start + to)
  end

  def editor(*times)
    times.each { |t| @user.heartbeats.create!(time: @start + t, project: "game", category: "coding", source_type: :direct_entry) }
  end

  test "adds only what editor heartbeats do not cover" do
    editor 0, 60, 120
    span 60, 300

    assert_equal({ "game" => 180 }, RecorderTime.new(@user).by_project)
    assert_equal 180, RecorderTime.new(@user).total
  end

  test "projects worked on at once count once in the total" do
    span 0, 100
    span 1, 100, project: "site"

    assert_equal({ "game" => 100, "site" => 99 }, RecorderTime.new(@user).by_project)
    assert_equal 100, RecorderTime.new(@user).total
  end

  test "keeps to the range and leaves out archived projects" do
    span 0, 100

    assert_empty RecorderTime.new(@user, range: (@start + 500)..(@start + 900)).by_project
    assert_empty RecorderTime.new(@user, without: [ "game" ]).by_project
  end

  test "splits a total into AI time and the rest, once where they overlap" do
    editor 0, 60, 120
    [ 200, 260 ].each { |t| @user.heartbeats.create!(time: @start + t, project: "game", category: "ai coding", source_type: :direct_entry) }
    @user.ai_blocks.create!(uid: "a", project: "game", next_at: @start + 340, replied_at: @start + 230,
                            seconds: 100, measured: 100, reply_words: 1, next_words: 1, text_hash: "x", flags: [], reason: "r", scrolled: true, typing_s: 0, tool_s: 0, verdict: "read")

    # AI covers 200 to 340: the editor's AI time to 260, the block from 240.
    total = @user.heartbeats.duration_seconds + RecorderTime.new(@user).by_project.fetch("game")

    assert_equal({ "game" => 140 }, RecorderTime.new(@user).ai_by_project("game" => total))
    assert_equal({ "site" => 0 }, RecorderTime.new(@user).ai_by_project("site" => 50))
  end

  test "the dashboard total is editor and recorder time together" do
    editor 0, 60, 120
    span 300, 400

    data = DashboardStats.new(user: @user).filterable_dashboard_data

    assert_equal 220, data[:total_time]
    assert_equal 220, data[:project_durations]["game"]
  end
end
