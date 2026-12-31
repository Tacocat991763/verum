module Api
  module Internal
    # For the rating machine. It is handed the text of blocks still waiting, so
    # its token is as sensitive as that text.
    class RatingsController < Api::Internal::ApplicationController
      BATCH = 5

      def index
        work = AiBlock.waiting.order(:updated_at, :id).limit(BATCH).filter_map { |block| AiPulledRating.next_request(block) }
        render json: { work: }
      end

      def create
        block = AiBlock.find_by(id: params[:block_id])
        AiPulledRating.answer(block, tier: params[:tier], body: params[:answer].to_s) if block
        head :no_content
      end

      private

      def authenticate!
        expected = ENV["VERUM_AI_WORKER_TOKEN"].presence
        allowed = expected && authenticate_with_http_token do |token, _|
          ActiveSupport::SecurityUtils.secure_compare(token, expected)
        end
        head :unauthorized unless allowed
      end
    end
  end
end
