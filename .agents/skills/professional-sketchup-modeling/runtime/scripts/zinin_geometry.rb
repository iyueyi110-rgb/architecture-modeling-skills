# Geometry helpers for the local zinin skill adapter.
# Loading this file defines methods only; run inside SketchUp via eval_ruby.
require 'json'

module ZininSkillGeometry
  extend self
  DICTIONARY = 'zinin_skill_adapter'.freeze unless const_defined?(:DICTIONARY)

  def number(value)
    n = Float(value)
    raise ArgumentError, 'non-finite coordinate' unless n.finite?
    n
  end

  def positive(value)
    n = number(value)
    raise ArgumentError, 'dimension must be at least 0.1 mm' if n < 0.1
    n
  end

  def point_mm(values)
    raise ArgumentError, 'expected three coordinates' unless values.length == 3
    Geom::Point3d.new(values.map { |v| number(v).mm })
  end

  def transaction(label)
    model = Sketchup.active_model
    model.start_operation(label, true)
    begin
      result = yield
      model.commit_operation
      result
    rescue Exception
      model.abort_operation
      raise
    end
  end

  def info(entity)
    bb = entity.bounds
    {
      entity_id: entity.entityID, persistent_id: entity.persistent_id,
      name: entity.name,
      bbox_mm: bb.empty? ? nil : {
        min: bb.min.to_a.map(&:to_mm), max: bb.max.to_a.map(&:to_mm)
      }
    }
  end

  def build_once(key, name)
    raise ArgumentError, 'empty operation key' if key.to_s.strip.empty?
    model = Sketchup.active_model
    raise 'active edit context: resolve scope before root-level creation' if model.active_path
    matches = model.entities.grep(Sketchup::Group).select do |g|
      g.get_attribute(DICTIONARY, 'operation_key') == key
    end
    raise 'ambiguous operation key' if matches.length > 1
    unless matches.empty?
      return {status: 'already_exists', object: info(matches.first)}
    end
    transaction("Zinin skill: #{name}") do
      group = model.entities.add_group
      group.name = name
      group.set_attribute(DICTIONARY, 'operation_key', key)
      yield group.entities
      raise 'empty build' if group.entities.length.zero?
      {status: 'created', object: info(group)}
    end
  end

  def prism_xy(entities, name, points_xy, height, z: 0)
    height = positive(height)
    z = number(z)
    raise ArgumentError, 'need at least three points' if points_xy.length < 3
    points = points_xy.map do |xy|
      raise ArgumentError, 'expected XY pair' unless xy.length == 2
      point_mm([xy[0], xy[1], z])
    end
    group = entities.add_group
    group.name = name
    face = group.entities.add_face(points)
    raise ArgumentError, 'invalid or degenerate XY profile' unless face && face.area > 0
    # Positive pushpull follows the face normal.
    face.reverse! if face.normal.z < 0
    face.pushpull(height.mm)
    raise 'prism is not a closed solid' unless group.manifold?
    group
  end

  def box(entities, name, dimensions, origin: [0, 0, 0])
    raise ArgumentError, 'expected three dimensions' unless dimensions.length == 3
    w, d, h = dimensions.map { |v| positive(v) }
    p = point_mm(origin)
    g = prism_xy(entities, name, [[0, 0], [w, 0], [w, d], [0, d]], h)
    g.transform!(Geom::Transformation.translation(p.to_a))
    g
  end

  def wall_x(entities, name, length, thickness, height, openings: [])
    length, thickness, height = [length, thickness, height].map { |v| positive(v) }
    holes = openings.map do |o|
      x, z = number(o.fetch(:x)), number(o.fetch(:z))
      w, h = positive(o.fetch(:width)), positive(o.fetch(:height))
      raise ArgumentError, 'opening outside wall' if x < 0 || z < 0 || x+w > length || z+h > height
      {x: x, z: z, width: w, height: h}
    end
    xs = ([0.0, length] + holes.flat_map { |o| [o[:x], o[:x]+o[:width]] }).uniq.sort
    zs = ([0.0, height] + holes.flat_map { |o| [o[:z], o[:z]+o[:height]] }).uniq.sort
    group = entities.add_group
    group.name = name
    count = 0
    xs.each_cons(2) do |x0, x1|
      zs.each_cons(2) do |z0, z1|
        cx, cz = (x0+x1)/2.0, (z0+z1)/2.0
        next if holes.any? { |o| cx > o[:x] && cx < o[:x]+o[:width] && cz > o[:z] && cz < o[:z]+o[:height] }
        box(group.entities, "#{name}_part_#{count}", [x1-x0, thickness, z1-z0], origin: [x0, 0, z0])
        count += 1
      end
    end
    raise ArgumentError, 'openings consume entire wall' if count.zero?
    group
  end

  def copy_instance(entities, source, name, offset_mm)
    raise ArgumentError, 'source must belong to the same parent entities' unless entities.to_a.include?(source)
    unless source.is_a?(Sketchup::Group) || source.is_a?(Sketchup::ComponentInstance)
      raise ArgumentError, 'source must be a group or component'
    end
    # A Group definition can become unique on instance operations. Convert the
    # intentional prototype to a component before promising shared instances.
    if source.is_a?(Sketchup::Group)
      source_name = source.name
      source = source.to_component
      source.name = source_name
    end
    offset = Geom::Transformation.translation(point_mm(offset_mm).to_a)
    instance = entities.add_instance(source.definition, offset * source.transformation)
    instance.name = name
    instance
  end
end

# The contents of this file are subject to the Common Public Attribution License Version 1.0 (the “License”); you may not use this file except in compliance with the License. You may obtain a copy of the License at https://opensource.org/license/cpal-1-0 or in the accompanying LICENSE. The License is based on the Mozilla Public License Version 1.1 but Sections 14 and 15 have been added to cover use of software over a computer network and provide for limited attribution for the Original Developer. In addition, Exhibit A has been modified to be consistent with Exhibit B.
# Software distributed under the License is distributed on an “AS IS” basis, WITHOUT WARRANTY OF ANY KIND, either express or implied. See the License for the specific language governing rights and limitations under the License.
# The Original Code is ADAI SketchUp Open Base.
# The Initial Developer is the ADAI SketchUp Open Base project (ADAI contributors).
# Portions created by ADAI contributors are Copyright 2026 ADAI contributors. All Rights Reserved.
# This adaptation is derived from the Original Code. See NOTICE for attribution and changes.
