// Compile against the patched source with -I<root> and host/stretch.cpp.
#define main original_stretch_main
#include "tests/stretch_test.cpp"
#undef main

int main() {
    int gaps=0, failures=0;
    for (unsigned block : {480u, 512u, 1024u}) {
        for (unsigned frame : {800u, 960u}) {
            for (int ms : {0, 150, 260, 300, 340, 380, 420, 500}) {
                int dry=0, late=0;
                for (int phase=0; phase<10; ++phase) {
                    PipeConfig config;
                    config.max_ratio = 8.0;
                    Sim sim(config,block);
                    sim.pipe.enable_scale_recovery();
                    for(int i=0;i<300+phase;i++) sim.run_frame(0.011,frame);
                    sim.t+=ms/1000.;
                    sim.device_until(sim.t);
                    for(int i=0;i<90;i++) sim.run_frame(0.011,frame);
                    dry+=sim.pipe.stats().dry;
                    late+=sim.pipe.tempo()!=1.;
                }
                std::printf("%u %u %d %d %d\n",block,frame,ms,dry,late);
                gaps+=dry;
                if ((ms <= 380 && dry) || late) ++failures;
            }
        }
    }
    std::printf("Total %d\n",gaps);
    return failures ? 1 : 0;
}
