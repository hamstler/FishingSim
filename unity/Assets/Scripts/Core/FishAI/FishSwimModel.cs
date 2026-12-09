using System;
using System.Collections.Generic;
using System.Numerics;

namespace FishingSim.Core.FishAI;

/// <summary>The water the fish live in: depth below the surface at a point (0 or less = land).</summary>
public interface IWaterVolume
{
    float DepthAt(float x, float z);
}

/// <summary>One visible fish. Position is horizontal (X, Z) plus <see cref="Depth"/> below the surface.</summary>
public sealed class FishAgent
{
    public int Id { get; init; }
    public string Species { get; init; } = "";
    public float Weight { get; init; }
    public int School { get; init; }
    public float MinDepth { get; init; } = 0.3f;
    public float MaxDepth { get; init; } = 6f;
    public float CruiseSpeed { get; init; } = 0.5f;

    /// <summary>Depth this fish likes to cruise at (inside its band; most fish keep to the upper half).</summary>
    public float Cruise { get; set; }

    public Vector2 Position;
    public Vector2 Velocity;
    public float Depth;

    /// <summary>Seconds of panic left after being spooked.</summary>
    public float Fear;

    /// <summary>On the hook: the fight drives it, the swim model leaves it alone.</summary>
    public bool Hooked;

    /// <summary>The body as drawn (m): nose-to-tail length and half its height with the fins (0 = a point). The whole
    /// body is kept in the water: under the surface and clear of the bed at the nose, the middle and the tail.</summary>
    public float Length { get; set; }
    public float HalfHeight { get; set; }

    /// <summary>The spot the school keeps to (weeds, the shallows, the pier); null = it roams the whole lake.</summary>
    public Vector2? Home;

    /// <summary>The shallowest water under the body after the last step (m).</summary>
    public float Bed { get; internal set; }

    internal float WanderAngle;

    public float Heading => MathF.Atan2(Velocity.X, Velocity.Y);
    public float Speed => Velocity.Length();
}

/// <summary>
/// Steering model for fish you can see in the water: wandering, shoaling with fish of the same school, keeping to
/// the species' depth band, avoiding the shore, and bolting away from a fast-moving or close angler. Pure logic
/// (System.Numerics), the scene node <c>World/FishPopulation</c> only draws the agents.
/// </summary>
public sealed class FishSwimModel
{
    public const float SchoolRadius = 4f;
    public const float SpookRadius = 6f;

    /// <summary>Calm fish drift away from a still angler closer than this, without panicking.</summary>
    public const float CalmDistance = 2.5f;
    public const float MinWaterDepth = 0.35f;

    /// <summary>How far under the rest level the waves' troughs reach (m): the fish keep their backs below it.</summary>
    public float SurfaceMargin { get; set; } = 0.04f;

    /// <summary>The room a fish keeps between its belly and the bed (m): more for a bigger fish.</summary>
    public static float Clearance(FishAgent a) => Clearance(a.Length);
    public static float Clearance(float length) => 0.04f + 0.08f * length;

    /// <summary>The least water the fish's body fits in: the surface margin, its height and the room over the bed.</summary>
    public float NeedDepth(FishAgent a) => NeedDepth(a.Length, a.HalfHeight);
    public float NeedDepth(float length, float halfHeight) => MathF.Max(MinWaterDepth, SurfaceMargin + 2f * halfHeight + Clearance(length) + 0.05f);

    /// <summary>The shallowest water under a body of <paramref name="length"/> lying along <paramref name="dir"/> with its
    /// middle at <paramref name="p"/> (the nose, the middle and the tail).</summary>
    public float BedUnder(Vector2 p, Vector2 dir, float length)
    {
        float d = _water.DepthAt(p.X, p.Y);
        float half = length * 0.5f;
        if (half > 0.01f)
        {
            d = MathF.Min(d, _water.DepthAt(p.X + dir.X * half, p.Y + dir.Y * half));
            d = MathF.Min(d, _water.DepthAt(p.X - dir.X * half, p.Y - dir.Y * half));
        }
        return d;
    }

    /// <summary>The depths the fish's middle may take over <paramref name="bed"/> m of water: its back under the surface
    /// margin, its belly the clearance over the bed. Water too shallow for the body keeps it off the bed (top > bottom).</summary>
    public void DepthRange(FishAgent a, float bed, out float top, out float bottom)
    {
        top = MathF.Max(0.05f, SurfaceMargin + a.HalfHeight + 0.02f);
        bottom = bed - a.HalfHeight - Clearance(a);
    }

    private static Vector2 DirOf(FishAgent a) =>
        a.Velocity.LengthSquared() > 1e-6f ? Vector2.Normalize(a.Velocity) : new Vector2(MathF.Sin(a.WanderAngle), MathF.Cos(a.WanderAngle));

    private readonly IRng _rng;
    private readonly IWaterVolume _water;
    private readonly List<FishAgent> _agents = new();
    private int _nextId;

    public IReadOnlyList<FishAgent> Agents => _agents;

    public FishSwimModel(IWaterVolume water, IRng rng)
    {
        _water = water;
        _rng = rng;
    }

    public void Clear() => _agents.Clear();

    public void Remove(FishAgent agent) => _agents.Remove(agent);

    /// <summary>A bait in the water: interested fish nearby swim to it (null = nothing in the water).</summary>
    public Vector2? Attractor { get; set; }

    /// <summary>How far (m) fish notice the bait.</summary>
    public float AttractRadius { get; set; } = 12f;

    /// <summary>0..1+ interest of a fish in the current bait (species, bait, depth, time of day); null = none.</summary>
    public Func<FishAgent, float>? Interest { get; set; }

    /// <summary>
    /// Picks the fish that takes the bait: a weighted random choice among calm, unhooked fish within
    /// <paramref name="radius"/> of <paramref name="at"/>, weighted by <paramref name="weight"/> and by closeness.
    /// Returns null when no fish nearby wants it.
    /// </summary>
    public FishAgent? PickNear(Vector2 at, float radius, Func<FishAgent, float> weight)
    {
        float total = 0f;
        var candidates = new List<(FishAgent Agent, float W)>();
        foreach (var a in _agents)
        {
            if (a.Hooked)
                continue;
            if (a.Hooked || a.Fear > 0f)
                continue;
            float d = Vector2.Distance(a.Position, at);
            if (d > radius)
                continue;
            float w = weight(a) * (1.5f - d / radius);
            if (w <= 0f)
                continue;
            candidates.Add((a, w));
            total += w;
        }
        if (total <= 0f)
            return null;
        float r = _rng.NextFloat() * total;
        foreach (var (agent, w) in candidates)
        {
            r -= w;
            if (r <= 0f)
                return agent;
        }
        return candidates[^1].Agent;
    }

    public FishAgent Spawn(string species, float weight, Vector2 position, int school, float minDepth, float maxDepth, float cruiseSpeed,
                           float length = 0f, float halfHeight = 0f)
    {
        var agent = new FishAgent
        {
            Id = _nextId++,
            Species = species,
            Weight = weight,
            School = school,
            MinDepth = minDepth,
            MaxDepth = maxDepth,
            CruiseSpeed = cruiseSpeed,
            Position = position,
            WanderAngle = _rng.Range(0f, (2f * MathF.PI)),
            Length = length,
            HalfHeight = halfHeight,
        };
        agent.Cruise = minDepth + (maxDepth - minDepth) * 0.5f * _rng.NextFloat() * _rng.NextFloat();
        agent.Velocity = new Vector2(MathF.Sin(agent.WanderAngle), MathF.Cos(agent.WanderAngle)) * cruiseSpeed;
        Settle(agent);
        _agents.Add(agent);
        return agent;
    }

    /// <summary>Puts a fish (placed or moved) at the depth it wants where it is now.</summary>
    public void Settle(FishAgent a)
    {
        a.Bed = BedUnder(a.Position, DirOf(a), a.Length);
        a.Depth = PreferredDepth(a, a.Bed);
    }

    /// <summary>Depth the fish wants over <paramref name="bed"/> m of water: inside its band, its body never touching
    /// the bed nor breaking the surface.</summary>
    public float PreferredDepth(FishAgent a, float bed)
    {
        float want = a.Cruise > 0f ? a.Cruise : (a.MinDepth + a.MaxDepth) * 0.5f;
        want = Math.Clamp(want, a.MinDepth, a.MaxDepth);
        // (the old floor: 15 cm over the bed for a point fish)
        return Fit(a, bed, MathF.Min(want, bed - 0.15f));
    }

    /// <summary>A depth for the fish's middle inside DepthRange (the bed wins when the water is too shallow).</summary>
    private float Fit(FishAgent a, float bed, float depth)
    {
        DepthRange(a, bed, out float top, out float bottom);
        if (bottom < top)
            return MathF.Max(bottom, 0.05f);
        return Math.Clamp(depth, top, bottom);
    }

    /// <summary>
    /// Advances every fish. <paramref name="threat"/> is the angler's position on the ground and
    /// <paramref name="threatSpeed"/> how fast they move (running on the shore spooks fish further away).
    /// </summary>
    private readonly Dictionary<int, List<FishAgent>> _bySchool = new();

    /// <summary>A splash or a thrashing fish at a point: the fish within the radius take fright (the nearer, the longer).</summary>
    public void Scare(Vector2 at, float radius, float seconds)
    {
        foreach (var a in _agents)
        {
            float d = Vector2.Distance(a.Position, at);
            if (!a.Hooked && d < radius)
                a.Fear = MathF.Max(a.Fear, 0.5f + seconds * (1f - d / radius));
        }
    }

    public void Step(float dt, Vector2 threat, float threatSpeed)
    {
        if (dt <= 0f)
            return;
        // A still angler is tolerated close by (a quarter of the radius: the fish keep a respectful distance and can be
        // watched); walking and running spook them further and further out.
        float spook = SpookRadius * (0.25f + 0.85f * MathF.Min(threatSpeed / 3f, 1.5f));
        // Shoal-mates are looked up per school, not across the whole lake (150 fish: 150 x school size, not 150²).
        // The lists are kept and only emptied (a new list per school every frame was 40-60 allocations a frame).
        foreach (var list in _bySchool.Values)
            list.Clear();
        foreach (var a in _agents)
        {
            if (!_bySchool.TryGetValue(a.School, out var list))
                _bySchool[a.School] = list = new List<FishAgent>();
            list.Add(a);
        }
        foreach (var a in _agents)
        {
            if (a.Hooked)
                continue;
            // Wander: a slowly drifting heading.
            a.WanderAngle += _rng.Range(-1.2f, 1.2f) * dt;
            var steer = new Vector2(MathF.Sin(a.WanderAngle), MathF.Cos(a.WanderAngle)) * a.CruiseSpeed;

            // Shoal with nearby fish of the same school (cohesion + alignment + separation).
            Vector2 centre = Vector2.Zero, heading = Vector2.Zero, push = Vector2.Zero;
            int mates = 0;
            foreach (var b in _bySchool[a.School])
            {
                if (ReferenceEquals(a, b))
                    continue;
                var d = b.Position - a.Position;
                float dist = d.Length();
                if (dist > SchoolRadius)
                    continue;
                mates++;
                centre += b.Position;
                heading += b.Velocity;
                if (dist < 0.6f && dist > 1e-4f)
                    push -= d / (dist * dist) * 0.15f;
            }
            if (mates > 0)
            {
                steer += (centre / mates - a.Position) * 0.4f;
                steer += (heading / mates - a.Velocity) * 0.5f;
                steer += push;
            }

            // Swim to a bait that interests this fish, and hover around it.
            if (Attractor is Vector2 bait && Interest != null && a.Fear <= 0f)
            {
                var toBait = bait - a.Position;
                float dist = toBait.Length();
                if (dist < AttractRadius && dist > 1e-3f)
                {
                    float interest = Math.Clamp(Interest(a), 0f, 1.5f);
                    if (interest > 0f)
                    {
                        float pull = dist > 1.2f ? 1.6f : -0.6f;     // come close, but do not crowd the float
                        steer += toBait / dist * a.CruiseSpeed * pull * interest;
                    }
                }
            }

            // Flee the angler.
            var away = a.Position - threat;
            float threatDist = away.Length();
            if (threatDist < spook && threatDist > 1e-4f)
                a.Fear = MathF.Max(a.Fear, 1.5f + (spook - threatDist) * 0.3f);
            if (a.Fear > 0f)
            {
                a.Fear -= dt;
                if (threatDist > 1e-4f)
                    steer += away / threatDist * a.CruiseSpeed * 4f;
            }
            else if (threatDist < CalmDistance && threatDist > 1e-4f)
                steer += away / threatDist * a.CruiseSpeed * 0.8f * (1f - threatDist / CalmDistance);

            // Keep to the spot the school likes (gently: a school roams some 10 m round it).
            if (a.Home is Vector2 home && a.Fear <= 0f)
            {
                var toHome = home - a.Position;
                float far = toHome.Length();
                if (far > 6f)
                    steer += toHome / far * a.CruiseSpeed * 0.5f * MathF.Min((far - 6f) / 10f, 1f);
            }

            // Keep off the shore: look ahead (further for a longer body) and turn towards water the body fits in.
            var dir = DirOf(a);
            float need = NeedDepth(a);
            float here = a.Bed;
            var ahead = a.Position + dir * (1.5f + a.Length);
            if (_water.DepthAt(ahead.X, ahead.Y) < need + 0.2f || here < need + 0.05f)
                steer += DeeperDirection(a.Position) * a.CruiseSpeed * (here < need ? 5f : 3f);

            float maxSpeed = a.CruiseSpeed * (a.Fear > 0f ? 4f : 1.6f);
            var v = a.Velocity + steer * dt * 2f;
            float len = v.Length();
            if (len > maxSpeed)
                v *= maxSpeed / len;
            a.Velocity = v;

            var next = a.Position + v * dt;
            var nextDir = v.LengthSquared() > 1e-8f ? Vector2.Normalize(v) : dir;
            float bed = BedUnder(next, nextDir, a.Length);
            if (bed < need && bed < here)
            {
                // Never into water the body does not fit in (the nose or the tail would go into the bed): stay and turn
                // towards deeper water over a few frames instead of moving on.
                var deeper = DeeperDirection(a.Position);
                a.Velocity = Vector2.Lerp(a.Velocity, deeper * a.CruiseSpeed * 0.5f, Math.Clamp(dt * 6f, 0f, 1f));
                a.WanderAngle = MathF.Atan2(deeper.X, deeper.Y);
                bed = BedUnder(a.Position, DirOf(a), a.Length);
            }
            else
            {
                a.Position = next;
            }

            float want = PreferredDepth(a, bed);
            a.Depth += (want - a.Depth) * Math.Clamp(dt * 0.8f, 0f, 1f);
            // the whole body in the water: the surface over its back, the bed under its nose, middle and tail
            a.Depth = Fit(a, bed, a.Depth);
            a.Bed = bed;
        }
    }

    /// <summary>Moves a whole school to a new spot (keeping the fish's places round its middle where the water lets
    /// them): the lake round the angler is kept alive however far they walk or row.</summary>
    public void MoveSchool(IReadOnlyList<FishAgent> school, Vector2 centre)
    {
        foreach (var a in school)
        {
            if (a.Hooked)
                continue;
            var p = centre + new Vector2(_rng.Range(-1.8f, 1.8f), _rng.Range(-1.8f, 1.8f));
            if (_water.DepthAt(p.X, p.Y) < NeedDepth(a) + 0.1f)
                p = centre;
            a.Position = p;
            a.Home = centre;
            a.Fear = 0f;
            a.WanderAngle = _rng.Range(0f, 2f * MathF.PI);
            a.Velocity = new Vector2(MathF.Sin(a.WanderAngle), MathF.Cos(a.WanderAngle)) * a.CruiseSpeed;
            Settle(a);
        }
    }

    private Vector2 DeeperDirection(Vector2 p)
    {
        Vector2 best = Vector2.Zero;
        float bestDepth = float.MinValue;
        for (int k = 0; k < 8; k++)
        {
            float ang = k / 8f * (2f * MathF.PI);
            var d = new Vector2(MathF.Sin(ang), MathF.Cos(ang));
            float depth = _water.DepthAt(p.X + d.X * 3f, p.Y + d.Y * 3f);
            if (depth > bestDepth)
            {
                bestDepth = depth;
                best = d;
            }
        }
        return best;
    }
}
