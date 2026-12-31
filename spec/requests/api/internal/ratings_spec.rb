require 'swagger_helper'

RSpec.describe 'Api::Internal::Ratings', type: :request, openapi_spec: 'admin/swagger.yaml' do
  before { ENV["VERUM_AI_WORKER_TOKEN"] = "test_worker_token" }
  after { ENV.delete("VERUM_AI_WORKER_TOKEN") }

  path '/api/internal/ratings' do
    get('Fetch rating work') do
      tags 'Internal'
      description 'For the Verum rating machine. Returns model requests for blocks waiting to be rated, including their text. Requires the VERUM_AI_WORKER_TOKEN environment variable as a bearer token.'
      security [ InternalToken: [] ]
      produces 'application/json'

      response(200, 'successful') do
        let(:Authorization) { "Bearer test_worker_token" }
        schema type: :object,
          properties: {
            work: {
              type: :array,
              items: {
                type: :object,
                properties: {
                  block_id: { type: :integer },
                  tier: { type: :string, enum: [ 'small', 'big' ] },
                  request: { type: :object, description: 'An OpenAI-style chat completion request.' }
                }
              }
            }
          }
        run_test!
      end

      response(401, 'wrong or missing token') do
        let(:Authorization) { "Bearer wrong" }
        run_test!
      end
    end

    post('Return a model answer') do
      tags 'Internal'
      description 'Takes the body a model answered with. The server decides the verdict and the counted time. Answers for blocks that have moved on are ignored.'
      security [ InternalToken: [] ]
      consumes 'application/json'

      parameter name: :payload, in: :body, schema: {
        type: :object,
        properties: {
          block_id: { type: :integer },
          tier: { type: :string, enum: [ 'small', 'big' ] },
          answer: { type: :string, description: 'The response body from the model.' }
        },
        required: [ 'block_id', 'tier', 'answer' ]
      }

      response(204, 'accepted') do
        let(:Authorization) { "Bearer test_worker_token" }
        let(:payload) { { block_id: 0, tier: 'big', answer: '{}' } }
        run_test!
      end

      response(401, 'wrong or missing token') do
        let(:Authorization) { "Bearer wrong" }
        let(:payload) { { block_id: 0, tier: 'big', answer: '{}' } }
        run_test!
      end
    end
  end
end
