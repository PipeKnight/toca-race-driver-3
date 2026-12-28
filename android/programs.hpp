// The boot programs whose translation is in this library. Discs of several countries can hold the same one.
//
// A further program: translate its boot file like the first one, compile the result with -Dgen=gen_NAME
// -Dregister_generated_code=register_generated_code_NAME, put the archive beside the first as libps2game-NAME.a and add a row here.
// Only the program of the chosen disc is registered, so the others cost storage and no work. The table of vector programs is found by
// content and serves them all.
#pragma once
#ifdef PERSONAL
void register_generated_code();
#define TRANSLATION(name) name
#else
#define TRANSLATION(name) nullptr       // the preview without game code interprets
#endif

namespace mobile {
struct Program {
    const char *sha256;                 // of the whole boot file
    void (*translation)();
};
inline constexpr Program programs[] = {
    {"350ec46060655197f383dc15ab893231f575d99bfe03f40257ab476525b3b34e", TRANSLATION(register_generated_code)},     // SLUS_211.82 = SLES_530.87; a public list gives SLES_530.88 the same CRC
};
// Only editions that were tried with their own disc.
inline constexpr char tried[] = "SLUS-21182 or SLES-53087";
}
#undef TRANSLATION
