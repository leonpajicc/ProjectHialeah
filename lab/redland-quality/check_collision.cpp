#include <vice/runtime/runtime.hpp>
#include <vice/jobs/jobs.hpp>
#include <vice/rigid_body/authored_simulation.hpp>
#include <iostream>
#include <iomanip>

int main(int argc, char** argv) {
    using namespace vice;
    if (argc != 3) return 2;
    auto loaded = runtime::load_project({.manifest = argv[1], .cooked_cache_root = argv[2]});
    if (!loaded.project) {
        std::cerr << loaded.diagnostics << '\n';
        return 1;
    }
    auto& project = *loaded.project;
    jobs::Scheduler jobs{jobs::SchedulerConfig{.worker_count = 1}};
    rigid_body::AuthoredSimulation simulation;
    std::string diagnostics;
    if (!runtime::reset_project_physics(*project.world, project.cooked_content_root, jobs,
                                       simulation, diagnostics)) {
        std::cerr << diagnostics << '\n';
        return 1;
    }
    std::cout << "x,z,y\n" << std::setprecision(9);
    for (int ix = 0; ix < 25; ++ix) {
        for (int iz = 0; iz < 25; ++iz) {
            const auto x = -79.84 + .8 * ix;
            const auto z = .11 + .8 * iz;
            const auto hit = simulation.raycast_solid(world::RegionId{1}, {x, 10, z}, {0, -1, 0}, 20);
            if (!hit || hit->entity == world::PersistentId{})
                return 1;
            std::cout << x << ',' << z << ',' << hit->point.y << '\n';
        }
    }
}
