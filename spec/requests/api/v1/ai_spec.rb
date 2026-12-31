require 'swagger_helper'

RSpec.describe 'Api::V1::Ai', type: :request do
  path '/api/v1/ai/fingerprints' do
    post('Record block fingerprints') do
      tags 'AI time'
      description 'Sent by the Verum recorder while it records. Takes an OAuth token with the recorder scope, or a user API key, as a Bearer token.'
      security [ { Bearer: [] } ]
      consumes 'application/json'
      parameter name: :body, in: :body, schema: {
        type: :object,
        properties: { fingerprints: { type: :array, items: { type: :string }, maxItems: 500 } },
        required: [ 'fingerprints' ]
      }

      response(204, 'recorded') do
        let(:Authorization) { "Bearer #{User.create!(timezone: 'UTC').api_keys.create!(name: 'recorder').token}" }
        let(:body) { { fingerprints: [ 'a' * 64 ] } }
        run_test!
      end

      response(401, 'missing or invalid API key') do
        let(:Authorization) { 'Bearer invalid' }
        let(:body) { { fingerprints: [ 'a' * 64 ] } }
        run_test!
      end
    end
  end

  path '/api/v1/ai/blocks' do
    post('Submit one AI block') do
      tags 'AI time'
      description 'One reply and next prompt. The verdict is "waiting" until a background job rates it; the text is kept encrypted until then, for at most 7 days. Sending a block again returns its current result.'
      security [ { Bearer: [] } ]
      consumes 'application/json'
      produces 'application/json'
      parameter name: :body, in: :body, schema: {
        type: :object,
        properties: {
          project: { type: :string }, repo: { type: :string }, git: { type: :object, nullable: true },
          block: { type: :object }
        },
        required: %w[project block]
      }

      response(422, 'malformed block') do
        let(:Authorization) { "Bearer #{User.create!(timezone: 'UTC').api_keys.create!(name: 'recorder').token}" }
        let(:body) { { project: 'game', block: {} } }
        run_test!
      end
    end
  end

  path '/api/v1/ai/spans' do
    post('Record hands-on time') do
      tags 'AI time'
      description 'Stretches of work in a coding tool between AI exchanges, as [start, end] epoch seconds. They add to project totals, never to leaderboards. Sending a start again replaces that stretch.'
      security [ { Bearer: [] } ]
      consumes 'application/json'
      parameter name: :body, in: :body, schema: {
        type: :object,
        properties: {
          project: { type: :string },
          spans: { type: :array, maxItems: 500, items: { type: :array, items: { type: :number }, minItems: 2, maxItems: 2 } }
        },
        required: %w[project spans]
      }

      response(204, 'recorded') do
        let(:Authorization) { "Bearer #{User.create!(timezone: 'UTC').api_keys.create!(name: 'recorder').token}" }
        let(:body) { { project: 'game', spans: [ [ 1_700_000_000, 1_700_000_060 ] ] } }
        run_test!
      end

      response(422, 'impossible times') do
        let(:Authorization) { "Bearer #{User.create!(timezone: 'UTC').api_keys.create!(name: 'recorder').token}" }
        let(:body) { { project: 'game', spans: [ [ 1_700_000_060, 1_700_000_000 ] ] } }
        run_test!
      end
    end
  end
end
