class AddAttendedToAiBlocks < ActiveRecord::Migration[8.1]
  def change
    add_column :ai_blocks, :attended, :jsonb # [[from, to], ...] the person was there
  end
end
