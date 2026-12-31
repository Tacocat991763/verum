require "test_helper"

class RecorderSignInTest < ActionDispatch::IntegrationTest
  setup do
    @recorder = OauthApplication.ensure_recorder!
    @user = create(:user)
    @verifier = "a" * 64
    @redirect = "http://127.0.0.1:54321/callback"
  end

  test "signed-out recorders are sent to Hack Club" do
    get "/oauth/authorize", params: authorize_params

    assert_redirected_to %r{/auth/hca\?continue=}
  end

  test "an approved recorder can upload, using PKCE and any local port" do
    token = exchange(@verifier)

    assert_response :success
    post api_v1_ai_fingerprints_path, params: { fingerprints: [ "a" * 64 ] },
      headers: { "Authorization" => "Bearer #{token}" }, as: :json
    assert_response :no_content
  end

  test "a stolen code is useless without the verifier" do
    exchange("b" * 64)

    assert_response :bad_request
  end

  test "a token without the recorder scope cannot upload" do
    token = Doorkeeper::AccessToken.create!(application: @recorder, resource_owner_id: @user.id, scopes: "profile")

    post api_v1_ai_fingerprints_path, params: { fingerprints: [ "a" * 64 ] },
      headers: { "Authorization" => "Bearer #{token.plaintext_token || token.token}" }, as: :json

    assert_response :unauthorized
  end

  private

  def authorize_params
    { client_id: @recorder.uid, redirect_uri: @redirect, response_type: "code", scope: "recorder", state: "s",
      code_challenge: Base64.urlsafe_encode64(Digest::SHA256.digest(@verifier), padding: false),
      code_challenge_method: "S256" }
  end

  def exchange(verifier)
    sign_in_as(@user)
    post "/oauth/authorize", params: authorize_params
    code = Rack::Utils.parse_query(URI(response.location).query)["code"]
    reset!
    post "/oauth/token", params: { grant_type: "authorization_code", client_id: @recorder.uid, code: code,
                                   redirect_uri: @redirect, code_verifier: verifier }
    response.parsed_body["access_token"]
  end
end
