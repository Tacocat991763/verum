# Endpoints for the Verum recorder. It signs in with OAuth and the "recorder"
# scope; a user's API key works too.
class Api::V1::Ai::BaseController < ActionController::API
  include UserApiAuthentication

  MAX_BODY = 5.megabytes

  before_action :check_size
  before_action :authenticate_user!

  private

  attr_reader :current_user

  def check_size
    render json: { error: "Too large." }, status: :content_too_large if request.content_length.to_i > MAX_BODY
  end

  def authenticate_user!
    @current_user = api_user_from_credentials(oauth_scopes: [ :recorder ])
    render json: { error: "Unauthorized" }, status: :unauthorized if @current_user.nil? || @current_user.pending_deletion?
  end
end
