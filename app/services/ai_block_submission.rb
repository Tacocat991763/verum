# Checks one uploaded block against its fingerprint and stores it. A block that
# needs rating keeps its text, encrypted, until AiRatingJob has judged it.
# Sending the same block again returns the first result.
class AiBlockSubmission < ApplicationService
  def self.call(...) = new(...).call

  class Invalid < StandardError; end

  LATE = 15.minutes # a fingerprint arriving later than this is flagged

  def initialize(user:, project:, repo:, git:, block:)
    @user = user
    @project = project
    @repo = repo
    @git = git
    @block = block
  end

  def call
    validate!
    existing || create
  rescue ActiveRecord::RecordNotUnique
    existing
  end

  private

  attr_reader :user, :project, :repo, :git, :block

  def existing = user.ai_blocks.find_by(uid: block["id"])

  def create
    flags = []
    fingerprint = user.ai_fingerprints.find_by(digest: AiBlock.fingerprint(block))
    # Refused rather than stored at zero, so it can be sent again once the fingerprint is here.
    raise Invalid, "No fingerprint for this block yet. Submit it again." if fingerprint.nil?

    if fingerprint.created_at.to_f - block["next_at"] > LATE
      flags << "fingerprint arrived late"
    end
    digests = [ AiBlock.text_digest(block["text"]), AiBlock.old_text_digest(block["text"]) ]
    flags << "text changed after recording" unless digests.include?(block["text_hash"])

    # Nothing is kept for a block that no rating could change.
    # With the reply to rate left out, there is nothing to show you engaged with it.
    withheld = AiBlock.left_out?(block["text"]["next_prompt"])
    rate = block["measured"] && !withheld && AiRating.configured?
    verdict = if withheld then "not_engaged" else rate ? "waiting" : "unrated" end
    seconds, explanation = AiBlock.count(block, verdict)

    saved = user.ai_blocks.create!(
      block.slice(*AiBlock::METRICS - [ "id" ]).merge(
        uid: block["id"], project: project.first(100), repo_url: repo.to_s.first(300).presence,
        git: git, attended: block["attended"], seconds: seconds, verdict: verdict, reason: explanation, flags: flags,
        pending_text: (block["text"].to_json if rate)
      )
    )
    AiRatingJob.perform_later(saved.id) if rate
    saved
  end

  def validate!
    valid = project.is_a?(String) && project.present? &&
      block.is_a?(Hash) && (block.keys - [ "attended" ]).sort == (AiBlock::METRICS + [ "text" ]).sort &&
      (AiBlock::FLOATS + AiBlock::INTEGERS).all? { |k| block[k].is_a?(Numeric) && block[k] >= 0 && block[k] < 1e11 } &&
      AiBlock::INTEGERS.all? { |k| block[k].is_a?(Integer) } &&
      AiBlock::BOOLEANS.all? { |k| block[k] == true || block[k] == false } &&
      %w[id project text_hash].all? { |k| block[k].is_a?(String) && block[k].present? } &&
      block["replied_at"] <= block["next_at"] && block["next_at"] <= Time.current.to_f + 60 &&
      valid_attended?(block) && valid_text?(block["text"])
    raise Invalid, "Malformed block." unless valid
  end

  # Separate stretches inside the block, adding up to no more than tool_s.
  def valid_attended?(block)
    spans = block.fetch("attended", [])
    return false unless spans.is_a?(Array) && spans.size <= 1000 &&
      spans.all? { |s| s.is_a?(Array) && s.size == 2 && s.all?(Numeric) && s[0] < s[1] }

    spans.sort.each_cons(2).all? { |a, b| a[1] <= b[0] + 0.1 } &&
      spans.all? { |from, to| from >= block["replied_at"] - 0.1 && to <= block["next_at"] + 0.1 } &&
      spans.sum { |from, to| to - from } <= block["tool_s"] + 1
  end

  def valid_text?(text)
    text.is_a?(Hash) && text.keys.sort == %w[history next_prompt prompt reply] &&
      text.values_at("prompt", "reply", "next_prompt").all?(String) &&
      text["history"].is_a?(Array) &&
      text["history"].all? { |pair| pair.is_a?(Array) && pair.length == 2 && pair.all?(String) }
  end
end
