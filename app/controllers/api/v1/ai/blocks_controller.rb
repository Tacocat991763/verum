class Api::V1::Ai::BlocksController < Api::V1::Ai::BaseController
  def create
    body = request.request_parameters
    saved = AiBlockSubmission.call(
      user: current_user, project: body["project"], repo: body["repo"],
      git: body["git"], block: body["block"]
    )
    render json: saved.slice(:seconds, :verdict, :reason, :flags)
  rescue AiBlockSubmission::Invalid => e
    render json: { error: e.message }, status: :unprocessable_entity
  rescue AiRating::Unavailable => e
    render json: { error: e.message }, status: :service_unavailable
  end
end
