# Checks one uploaded block against its fingerprint, has it rated and stores the
# result without the text. Sending the same block again returns the first result.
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
    if fingerprint.nil?
      flags << "no matching fingerprint"
    elsif fingerprint.created_at.to_f - block["next_at"] > LATE
      flags << "fingerprint arrived late"
    end
    flags << "text changed after recording" if AiBlock.text_digest(block["text"]) != block["text_hash"]

    # Rated before writing, so no transaction is held open during the model call.
    verdict, reason = block["measured"] ? AiRating.call(metrics: block, text: block["text"]) : [ "unrated", "Not recorded." ]
    seconds, explanation = AiBlock.count(block, verdict)
    seconds = 0.0 if fingerprint.nil?

    user.ai_blocks.create!(
      block.slice(*AiBlock::METRICS - [ "id" ]).merge(
        uid: block["id"], project: project.first(100), repo_url: repo.to_s.first(300).presence,
        git: git, seconds: seconds, verdict: verdict,
        reason: [ explanation, reason ].compact_blank.join(" ").first(500), flags: flags
      )
    )
  end

  def validate!
    valid = project.is_a?(String) && project.present? &&
      block.is_a?(Hash) && block.keys.sort == (AiBlock::METRICS + [ "text" ]).sort &&
      (AiBlock::FLOATS + AiBlock::INTEGERS).all? { |k| block[k].is_a?(Numeric) && block[k] >= 0 && block[k] < 1e11 } &&
      AiBlock::INTEGERS.all? { |k| block[k].is_a?(Integer) } &&
      AiBlock::BOOLEANS.all? { |k| block[k] == true || block[k] == false } &&
      %w[id project text_hash].all? { |k| block[k].is_a?(String) && block[k].present? } &&
      block["replied_at"] <= block["next_at"] && block["next_at"] <= Time.current.to_f + 60 &&
      valid_text?(block["text"])
    raise Invalid, "Malformed block." unless valid
  end

  def valid_text?(text)
    text.is_a?(Hash) && text.keys.sort == %w[history next_prompt prompt reply] &&
      text.values_at("prompt", "reply", "next_prompt").all?(String) &&
      text["history"].is_a?(Array) &&
      text["history"].all? { |pair| pair.is_a?(Array) && pair.length == 2 && pair.all?(String) }
  end
end
