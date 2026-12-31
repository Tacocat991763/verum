# Hands-on stretches from the recorder. Sending one again replaces it.
class Api::V1::Ai::SpansController < Api::V1::Ai::BaseController
  MAX_SPANS = 500

  def create
    project = params[:project]
    spans = request.request_parameters["spans"]
    valid = project.is_a?(String) && spans.is_a?(Array) && spans.size <= MAX_SPANS &&
      spans.all? { |s| s.is_a?(Array) && s.size == 2 && s.all?(Numeric) }
    return render_invalid("Send a project and up to #{MAX_SPANS} [start, end] pairs.") unless valid

    RecorderSpan.transaction do
      spans.each do |started_at, ended_at|
        span = RecorderSpan.find_or_initialize_by(user_id: current_user.id, started_at: started_at.to_f)
        span.update!(project: project.first(100), ended_at: ended_at.to_f)
      end
    end
    head :no_content
  rescue ActiveRecord::RecordInvalid => e
    render_invalid(e.record.errors.full_messages.to_sentence)
  end

  private

  def render_invalid(message) = render json: { error: message }, status: :unprocessable_entity
end
